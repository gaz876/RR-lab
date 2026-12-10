/* Read-only check of the calling process's actual cgroup v2 enrollment.
 * Run before service work, not as evidence of future containment.
 * No arbitrary PID/path, migration, signals, exec or configuration changes.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <sys/vfs.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#define CGMAGIC 0x63677270L
#define PROCMAGIC 0x9fa0L
static int trusted(int fd,int dir,unsigned long magic){
    struct stat s;struct statfs fs;
    return fd>=0&&!fstat(fd,&s)&&!s.st_uid&&!s.st_gid&&!(s.st_mode&0022)&&
        (dir?S_ISDIR(s.st_mode):S_ISREG(s.st_mode))&&!fstatfs(fd,&fs)&&(unsigned long)fs.f_type==magic;
}
static int child(int p,const char *name,int dir,unsigned long magic){
    int f=openat(p,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC|(dir?O_DIRECTORY:0));
    if(!trusted(f,dir,magic)){if(f>=0)close(f);return -1;}
    return f;
}
static int read_all(int f,char *b,size_t cap){
    size_t n=0;
    while(n<cap){
        ssize_t z=read(f,b+n,cap-n);
        if(z<0&&errno==EINTR)continue;
        if(z<0)return -1;
        if(!z)return (int)n;
        n+=(size_t)z;
    }
    return -1;
}
static int membership(const char *b,int n,const char *service){
    char expected[128];
    int z=snprintf(expected,sizeof(expected),"0::/services/%s/instance1\n",service);
    return z>0&&(size_t)z<sizeof(expected)&&n==z&&!memcmp(b,expected,(size_t)z);
}
static int contains_pid(const char *b,int n,pid_t pid){
    if(n<=0||b[n-1]!='\n')return 0;
    char want[32];int w=snprintf(want,sizeof(want),"%ld",(long)pid);
    if(w<=0||(size_t)w>=sizeof(want))return 0;
    int found=0;
    for(int i=0;i<n;){
        int begin=i;
        while(i<n&&b[i]!='\n'){
            if(b[i]<'0'||b[i]>'9'||i-begin>=10)return 0;
            i++;
        }
        if(i==begin||b[begin]=='0'||i==n)return 0;
        if(i-begin==w&&!memcmp(b+begin,want,(size_t)w))found++;
        i++;
    }
    return found==1;
}
static int check_enrollment(const char *service){
    if(getuid()||geteuid())return 2;
    if(strcmp(service,"rr-update")&&strcmp(service,"rr-diagnostics-v3"))return 2;
    int rc=3,p=-1,self=-1,c=-1,root=-1,services=-1,s=-1,i=-1,procs=-1;
    struct stat own_ns,init_ns;
    /* Namespace-relative paths are not globally meaningful. */
    if(stat("/proc/self/ns/cgroup",&own_ns)||stat("/proc/1/ns/cgroup",&init_ns)||
       own_ns.st_dev!=init_ns.st_dev||own_ns.st_ino!=init_ns.st_ino)goto out;
    p=child(AT_FDCWD,"/proc",1,PROCMAGIC);
    char pid[32];int z=snprintf(pid,sizeof(pid),"%ld",(long)getpid());
    if(p<0||z<=0||(size_t)z>=sizeof(pid))goto out;
    self=child(p,pid,1,PROCMAGIC);
    if(self<0)goto out;
    c=child(self,"cgroup",0,PROCMAGIC);
    char buf[4096];
    if(c<0||!membership(buf,read_all(c,buf,sizeof(buf)),service))goto out;
    root=child(AT_FDCWD,"/sys/fs/cgroup",1,CGMAGIC);
    if(root<0)goto out;
    services=child(root,"services",1,CGMAGIC);
    if(services<0)goto out;
    s=child(services,service,1,CGMAGIC);
    if(s<0)goto out;
    i=child(s,"instance1",1,CGMAGIC);
    if(i<0)goto out;
    procs=child(i,"cgroup.procs",0,CGMAGIC);
    if(procs<0||!contains_pid(buf,read_all(procs,buf,sizeof(buf)),getpid()))goto out;
    /* Reopen membership to reject an observed migration during the check. */
    close(c);c=child(self,"cgroup",0,PROCMAGIC);
    if(c<0||!membership(buf,read_all(c,buf,sizeof(buf)),service))goto out;
    rc=0;
out:
    if(procs>=0)close(procs);
    if(i>=0)close(i);
    if(s>=0)close(s);
    if(services>=0)close(services);
    if(root>=0)close(root);
    if(c>=0)close(c);
    if(self>=0)close(self);
    if(p>=0)close(p);
    return rc;
}

#ifndef RR_ENROLLMENT_LIBRARY
int main(int argc,char **argv){
    if(argc!=2)return 2;
    int rc=check_enrollment(argv[1]);
    if(!rc)puts("observed_enrolled");
    return rc;
}
#endif
