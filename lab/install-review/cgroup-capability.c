/* Read-only native capability probe. No mount, mkdir, write, signals or control.
 * Group existence is NOT evidence that a service or its descendants enrolled.
 * No PID, hostname, controller names, or configuration is emitted.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <sys/vfs.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <errno.h>
#define ROOT "/sys/fs/cgroup"
#define CG2_MAGIC 0x63677270L
static int trusted(int fd,int dir,int cg){
    struct stat s;
    struct statfs fs;
    if(fd<0||fstat(fd,&s)||s.st_uid||s.st_gid||(s.st_mode&0022))return 0;
    if(dir?!S_ISDIR(s.st_mode):!S_ISREG(s.st_mode))return 0;
    return !cg||(!fstatfs(fd,&fs)&&(unsigned long)fs.f_type==CG2_MAGIC);
}
static int open_dir(int d,const char *name,int cg){
    int f=openat(d,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(!trusted(f,1,cg)){if(f>=0)close(f);return -1;}
    return f;
}
static int readable(int d,const char *name){
    int f=openat(d,name,O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
    if(!trusted(f,0,1)){if(f>=0)close(f);return 0;}
    char buf[513];size_t n=0;int ok=0;
    while(n<sizeof(buf)){
        ssize_t z=read(f,buf+n,sizeof(buf)-n);
        if(z<0&&errno==EINTR)continue;
        if(z<0)break;
        if(!z){ok=1;break;}
        n+=(size_t)z;
    }
    if(n>=sizeof(buf))ok=0;
    if(close(f))ok=0;
    return ok;
}
static int group(int services,const char *name){
    if(services<0)return 0;
    int s=open_dir(services,name,1);
    if(s<0)return 0;
    int i=open_dir(s,"instance1",1);
    int ok=i>=0&&readable(i,"cgroup.events");
    if(i>=0)close(i);
    close(s);
    return ok;
}
int main(int argc,char **argv){
    (void)argv;
    if(argc!=1||getuid()||geteuid())return 2;
    int root=open_dir(AT_FDCWD,ROOT,1);
    int detected=root>=0&&readable(root,"cgroup.controllers")&&readable(root,"cgroup.subtree_control");
    int services=detected?open_dir(root,"services",1):-1;
    int update=group(services,"rr-update"),diag=group(services,"rr-diagnostics-v3");
    if(services>=0)close(services);
    if(root>=0)close(root);
    printf("{\"cgroup_v2\":\"%s\",\"update_instance\":\"%s\",\"diagnostics_instance\":\"%s\",\"containment\":\"unverified\"}\n",
           detected?"detected":"unverified",update?"observed":"unverified",diag?"observed":"unverified");
    return detected?0:3;
}
