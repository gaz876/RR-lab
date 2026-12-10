/* Fixed policy transaction. Root only, no setuid, network, exec or arbitrary paths.
 * A durable guard blocks updater and other policy writers until commit.
 * Interrupted transactions require explicit owner review, not automatic reset. */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <pwd.h>
#include <errno.h>
#include <signal.h>
#define CONF "/etc/rr-update"
static int absent(int fd,const char *name){
    struct stat s;
    return fstatat(fd,name,&s,AT_SYMLINK_NOFOLLOW)<0&&errno==ENOENT;
}
static int marker(int dir,gid_t gid,char value[3]){
    int fd=openat(dir,"enabled",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(fd<0)return -1;
    struct stat s;
    int bad=fstat(fd,&s)||!S_ISREG(s.st_mode)||s.st_uid||s.st_gid!=gid||
        (s.st_mode&07777)!=0640||s.st_nlink!=1||s.st_size!=2||
        read(fd,value,3)!=2||(value[0]!='0'&&value[0]!='1')||value[1]!='\n';
    if(close(fd))bad=1;
    return bad?-1:0;
}
static int create(int dir,const char *name,gid_t gid,mode_t mode,const char *value){
    int fd=openat(dir,name,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return -1;
    int bad=fchown(fd,0,gid)||fchmod(fd,mode)||write(fd,value,2)!=2||fsync(fd);
    if(close(fd))bad=1;
    return bad?-1:0;
}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=2)return 2;
    const char *want=!strcmp(argv[1],"--enable")?"1\n":!strcmp(argv[1],"--disable")?"0\n":NULL;
    if(!want)return 2;
    alarm(8);
    struct passwd *pw=getpwnam("rrupdate");
    if(!pw||!pw->pw_uid||!pw->pw_gid)return 3;
    gid_t gid=pw->pw_gid;
    int dir=open(CONF,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(dir<0)return 3;
    struct stat s;char current[3];int rc=3;
    if(fstat(dir,&s)||s.st_uid||s.st_gid!=gid||(s.st_mode&07777)!=0750||marker(dir,gid,current))goto done;
    if(!absent(dir,".enabled-next")||!absent(dir,".policy-value")){rc=6;goto done;}
    /* Always take exclusive guard, even for an apparent no-op: never acknowledge
     * an unsynced concurrent change. The guard remains until durable publication. */
    if(create(dir,".enabled-next",0,0600,want)||fsync(dir))goto done;
    if(!absent(dir,".policy-value")||marker(dir,gid,current))goto done;
    if(current[0]!=want[0]){
        if(create(dir,".policy-value",gid,0640,want)||fsync(dir)||
           renameat(dir,".policy-value",dir,"enabled")||fsync(dir))goto done;
    }else{
        int fd=openat(dir,"enabled",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
        if(fd<0)goto done;
        int bad=fsync(fd);if(close(fd))bad=1;
        if(bad||fsync(dir))goto done;
    }
    if(marker(dir,gid,current)||current[0]!=want[0])goto done;
    if(unlinkat(dir,".enabled-next",0)||fsync(dir))goto done;
    rc=0;
done:
    close(dir);return rc;
}
