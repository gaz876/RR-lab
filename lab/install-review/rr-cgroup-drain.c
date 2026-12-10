/* Independent cgroup drain candidate.
 * Opens both fixed instance groups before a fixed stop adapter, holds group
 * descriptors throughout, verifies same filesystem identity and empty groups.
 * No arbitrary command, group migration, kill of service PIDs or gate release.
 * This is not authorization to install; external writers must be serialized.
 */
#define _GNU_SOURCE
#define RR_CGROUP_EVENTS_LIBRARY
#include "cgroup-events.c"
#include <sys/stat.h>
#include <sys/vfs.h>
#include <sys/wait.h>
#include <sys/resource.h>
#include <sys/file.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <time.h>
#include <signal.h>
#define ROOT "/sys/fs/cgroup"
#define ETC "/etc"
#define ADAPTER "/usr/libexec/rr-install-supervisor/stop-rr-services.sh"
#define OBSERVER "/usr/libexec/rr-install-supervisor/observe-quiescence.sh"
#define COMMIT "/usr/libexec/rr-install-supervisor/commit-rr-stop.sh"
#define MAGIC 0x63677270L
static const char *const services[]={"rr-update","rr-diagnostics-v3"};
static int token_ok(const char *s){
    if(strlen(s)!=64)return 0;
    int nonzero=0;
    for(size_t i=0;i<64;i++){
        if(!((s[i]>='a'&&s[i]<='f')||(s[i]>='0'&&s[i]<='9')))return 0;
        if(s[i]!='0')nonzero=1;
    }
    return nonzero;
}
static int trusted(int fd,int dir,int cg){
    struct stat s;struct statfs fs;
    return fd>=0&&!fstat(fd,&s)&&!s.st_uid&&!s.st_gid&&!(s.st_mode&0022)&&
        (dir?S_ISDIR(s.st_mode):S_ISREG(s.st_mode))&&
        (!cg||(!fstatfs(fd,&fs)&&(unsigned long)fs.f_type==MAGIC));
}
static int open_checked(int parent,const char *name,int dir,int cg){
    int f=openat(parent,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC|(dir?O_DIRECTORY:0));
    if(!trusted(f,dir,cg)){if(f>=0)close(f);return -1;}
    return f;
}
/* Lock the owner-provisioned journal directory, never create/unlink a lockfile.
 * Deliberately inherit this open file description through the fixed adapters,
 * so a surviving child also keeps other cooperating sessions excluded. */
static int session_lock(void){
    int d=open_checked(AT_FDCWD,ETC,1,0),s=-1;
    struct stat st;
    if(d<0)return -1;
    if(fstat(d,&st)||(st.st_mode&07777)!=0755)goto out;
    s=open_checked(d,"rr-install-journal",1,0);
    if(s<0)goto out;
    if(fstat(s,&st)||(st.st_mode&07777)!=0700||flock(s,LOCK_EX|LOCK_NB)||fcntl(s,F_SETFD,0)){
        close(s);s=-1;
    }
out:
    close(d);
    return s;
}
static int instance(int index){
    int root=open_checked(AT_FDCWD,ROOT,1,1),p=-1,s=-1,i=-1;
    if(root>=0)p=open_checked(root,"services",1,1);
    if(p>=0)s=open_checked(p,services[index],1,1);
    if(s>=0)i=open_checked(s,"instance1",1,1);
    if(s>=0)close(s);
    if(p>=0)close(p);
    if(root>=0)close(root);
    return i;
}
static int identical(int a,int b){
    struct stat x,y;
    return a>=0&&b>=0&&!fstat(a,&x)&&!fstat(b,&y)&&x.st_dev==y.st_dev&&x.st_ino==y.st_ino&&x.st_nlink>0&&y.st_nlink>0;
}
static int events(int fd){
    int f=open_checked(fd,"cgroup.events",0,1);
    if(f<0)return 3;
    char b[257];size_t n=0;int rc=3;
    while(n<sizeof(b)){
        ssize_t z=read(f,b+n,sizeof(b)-n);
        if(z<0&&errno==EINTR)continue;
        if(z<0)break;
        if(!z){rc=classify_events(b,n);break;}
        n+=(size_t)z;
    }
    if(close(f))rc=3;
    return rc;
}
static int observe(int fd,int index){
    int fresh=instance(index);
    int rc=identical(fd,fresh)?events(fd):3;
    if(fresh>=0)close(fresh);
    return rc;
}
static int pause_ms(long ms){
    struct timespec t={ms/1000,(ms%1000)*1000000};
    return nanosleep(&t,NULL);
}
static int monotonic(struct timespec *t){return clock_gettime(CLOCK_MONOTONIC,t);}
static int elapsed(const struct timespec *start,long max){
    struct timespec now;
    return monotonic(&now)||now.tv_sec-start->tv_sec>=max;
}
static int run_adapter(const char *path,const char *token){
    int f=open_checked(AT_FDCWD,path,0,0);
    struct stat s;
    if(f<0)return 3;
    int ok=!fstat(f,&s)&&(s.st_mode&07777)==0644&&s.st_nlink==1;
    close(f);
    if(!ok)return 3;
    struct timespec start;
    if(monotonic(&start))return 3;
    pid_t pid=fork();
    if(pid<0)return 3;
    if(!pid){
        struct rlimit core={0,0};
        if(setrlimit(RLIMIT_CORE,&core)||chdir("/"))_exit(3);
        int null=open("/dev/null",O_WRONLY|O_CLOEXEC);
        if(null<0||dup2(null,STDOUT_FILENO)<0)_exit(3);
        if(null!=STDOUT_FILENO)close(null);
        char *const args[]={(char *)"/bin/sh",(char *)path,(char *)token,NULL};
        char *const env[]={(char *)"PATH=/usr/sbin:/usr/bin:/sbin:/bin",(char *)"LC_ALL=C",NULL};
        execve("/bin/sh",args,env);
        _exit(3);
    }
    /* No force-kill fallback for services. Adapter has its own command limits.
     * On timeout the transaction stays blocked; never retry the adapter. */
    for(;;){
        int status=0;
        pid_t w=waitpid(pid,&status,WNOHANG);
        if(w==pid)return WIFEXITED(status)&&WEXITSTATUS(status)==0?0:3;
        if(w<0&&errno!=EINTR)return 3;
        if(elapsed(&start,30)||pause_ms(100))return 3;
    }
}
int main(int argc,char **argv){
    if(argc!=2||getuid()||geteuid()||!token_ok(argv[1]))return 2;
    struct stat a,b;
    if(stat("/proc/self/ns/cgroup",&a)||stat("/proc/1/ns/cgroup",&b)||a.st_dev!=b.st_dev||a.st_ino!=b.st_ino)return 3;
    int session=session_lock();
    if(session<0)return 6;
    int f[2]={-1,-1},rc=3;
    for(int k=0;k<2;k++){
        f[k]=instance(k);
        if(f[k]<0||observe(f[k],k)==3)goto done;
    }
    if(run_adapter(ADAPTER,argv[1]))goto done;
    struct timespec start;
    if(monotonic(&start))goto done;
    for(;;){
        int u=observe(f[0],0),d=observe(f[1],1);
        if(u==3||d==3)goto done;
        if(!u&&!d){
            if(pause_ms(100))goto done;
            if(observe(f[0],0)!=0||observe(f[1],1)!=0)goto done;
            if(run_adapter(OBSERVER,argv[1]))goto done;
            if(observe(f[0],0)!=0||observe(f[1],1)!=0)goto done;
            if(run_adapter(COMMIT,argv[1]))goto done;
            if(observe(f[0],0)!=0||observe(f[1],1)!=0)goto done;
            puts("observed_drained");rc=0;
            goto done;
        }
        if(elapsed(&start,300)){rc=6;goto done;}
        if(pause_ms(200))goto done;
    }
done:
    for(int k=0;k<2;k++)if(f[k]>=0)close(f[k]);
    close(session);
    return rc;
}
