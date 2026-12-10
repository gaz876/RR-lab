/* Root-only fixed-path durability primitive. Trusted caller validates signed
 * contents and owns the shared recovery/promotion lock. No installation. */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <pwd.h>
#include <errno.h>
#define CONF "/etc/rr-update"
static int dir(int parent,const char *name,gid_t gid,mode_t mode){
    int fd=openat(parent,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat s;
    if(fd<0)return -1;
    if(fstat(fd,&s)||s.st_uid||s.st_gid!=gid||(s.st_mode&07777)!=mode){close(fd);return -1;}
    return fd;
}
static int absent(int fd,const char *n){
    struct stat s;return fstatat(fd,n,&s,AT_SYMLINK_NOFOLLOW)<0&&errno==ENOENT;
}
static int syncfile(int parent,const char *name,off_t max){
    int fd=openat(parent,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    struct stat s;
    if(fd<0)return -1;
    int bad=fstat(fd,&s)||!S_ISREG(s.st_mode)||s.st_uid||s.st_gid||
        (s.st_mode&07777)!=0600||s.st_nlink!=1||s.st_size<1||s.st_size>max||fsync(fd);
    if(close(fd))bad=1;
    return bad?-1:0;
}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=2)return 2;
    int floor=!strcmp(argv[1],"--floor");
    if(!floor&&strcmp(argv[1],"--ready"))return 2;
    struct passwd *pw=getpwnam("rrupdate");
    if(!pw||!pw->pw_uid||!pw->pw_gid)return 2;
    int conf=dir(AT_FDCWD,CONF,pw->pw_gid,0750);
    if(conf<0)return 3;
    int store=dir(conf,"store",0,0700),pending=-1,rc=3;
    if(store<0||!absent(store,"ready"))goto done;
    pending=dir(store,".pending",0,0700);
    if(pending<0||syncfile(pending,"manifest.txt",2048)||
       syncfile(pending,"manifest.sig",512)||syncfile(pending,"package.bin",2097152)||
       fsync(pending)||fsync(store)||syncfile(store,"floor",256))goto done;
    if(floor){
        if(syncfile(store,".floor-next",256)||fsync(store)||
           renameat(store,".floor-next",store,"floor")||fsync(store))goto done;
    }else{
        if(!absent(store,".floor-next")||
           renameat(store,".pending",store,"ready")||fsync(store))goto done;
    }
    rc=0;
done:
    if(pending>=0)close(pending);
    if(store>=0)close(store);
    close(conf);return rc;
}
