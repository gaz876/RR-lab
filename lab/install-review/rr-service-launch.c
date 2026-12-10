/* Independent guarded service launcher candidate. Fixed commands only.
 * Not installed in procd templates yet. No manager or service control.
 * Cooperating gate writer uses the same /etc lock. Release at exec is NOT
 * a lifetime lock; verified cgroup drain remains mandatory for installation.
 */
#define RR_ENROLLMENT_LIBRARY
#include "cgroup-enrollment.c"
#include <sys/file.h>
#include <sys/resource.h>
#define ETC "/etc"
#define PACKAGE_ROOT "/usr/libexec/rr-diagnostics-v3"
static int owned(int fd,int dir,mode_t mode){
    struct stat s;
    return fd>=0&&!fstat(fd,&s)&&!s.st_uid&&!s.st_gid&&
        (dir?S_ISDIR(s.st_mode):S_ISREG(s.st_mode))&&
        (s.st_mode&07777)==mode&&(dir||s.st_nlink==1);
}
static int open_owned(int p,const char *name,int dir,mode_t mode){
    int f=openat(p,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC|(dir?O_DIRECTORY:0));
    if(!owned(f,dir,mode)){if(f>=0)close(f);return -1;}
    return f;
}
int main(int argc,char **argv){
    if(argc!=2||getuid()||geteuid())return 2;
    const char *name=argv[1],*section,*script,*full;
    if(!strcmp(name,"rr-update")){
        section="update";script="update-loop.sh";full=PACKAGE_ROOT "/lab/update/update-loop.sh";
    }else if(!strcmp(name,"rr-diagnostics-v3")){
        section="luci";script="unified-loop.sh";full=PACKAGE_ROOT "/lab/luci/unified-loop.sh";
    }else return 2;
    int rc=3,d=-1,u=-1,l=-1,b=-1,lab=-1,s=-1,f=-1;
    struct stat st;
    umask(077);
    d=open_owned(AT_FDCWD,ETC,1,0755);
    if(d<0||flock(d,LOCK_SH|LOCK_NB))goto out;
    if(!fstatat(d,"rr-install-in-progress",&st,AT_SYMLINK_NOFOLLOW)){rc=6;goto out;}
    if(errno!=ENOENT)goto out;
    u=open_owned(AT_FDCWD,"/usr",1,0755);
    if(u<0)goto out;
    l=open_owned(u,"libexec",1,0755);
    if(l<0)goto out;
    b=open_owned(l,"rr-diagnostics-v3",1,0755);
    if(b<0)goto out;
    lab=open_owned(b,"lab",1,0755);
    if(lab<0)goto out;
    s=open_owned(lab,section,1,0755);
    if(s<0)goto out;
    f=open_owned(s,script,0,0644);
    if(f<0||check_enrollment(name))goto out;
    /* Same process becomes shell; cgroup inheritance is not inferred from
     * an external probe. Environment is fixed, no arbitrary arguments. */
    struct rlimit core={0,0};
    if(setrlimit(RLIMIT_CORE,&core)||chdir("/"))goto out;
    char *const args[]={(char *)"/bin/sh",(char *)full,NULL};
    char *const env[]={(char *)"PATH=/usr/sbin:/usr/bin:/sbin:/bin",(char *)"LC_ALL=C",NULL};
    execve("/bin/sh",args,env);
out:
    if(f>=0)close(f);
    if(s>=0)close(s);
    if(lab>=0)close(lab);
    if(b>=0)close(b);
    if(l>=0)close(l);
    if(u>=0)close(u);
    if(d>=0)close(d);
    return rc;
}
