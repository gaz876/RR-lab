/* Recreate only volatile directories after boot. No policy, clock, floor,
 * account or persistent-store provisioning; no cleanup or installation. */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <sys/statfs.h>
#include <linux/magic.h>
#include <fcntl.h>
#include <unistd.h>
#include <pwd.h>
#include <grp.h>
#include <errno.h>
#include <string.h>
#define TMP "/tmp"
#define CONF "/etc/rr-update"
static int dir_ok(int fd,uid_t uid,gid_t gid,mode_t mode){
    struct stat s;
    return fd>=0&&!fstat(fd,&s)&&S_ISDIR(s.st_mode)&&s.st_uid==uid&&s.st_gid==gid&&(s.st_mode&07777)==mode;
}
static int open_dir(int parent,const char *name){
    return openat(parent,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
}
static int absent(int fd,const char *n){
    struct stat s;
    return fstatat(fd,n,&s,AT_SYMLINK_NOFOLLOW)<0&&errno==ENOENT;
}
static int provision(int tmp,const char *name,uid_t uid,gid_t gid){
    if(mkdirat(tmp,name,0700)){
        if(errno!=EEXIST)return -1;
        int fd=open_dir(tmp,name);
        int ok=dir_ok(fd,uid,gid,0700);
        if(fd>=0)close(fd);
        return ok?0:-1;
    }
    // Newly created as root inside a sticky root-owned parent. Never repair
    // ownership or permissions of any existing entry.
    int fd=open_dir(tmp,name);
    if(!dir_ok(fd,0,0,0700)){if(fd>=0)close(fd);return -1;}
    int bad=fchown(fd,uid,gid)||!dir_ok(fd,uid,gid,0700);
    if(close(fd))bad=1;
    return bad?-1:0;
}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=1)return 2;
    (void)argv;umask(077);
    struct passwd *pw=getpwnam("rrupdate");
    if(!pw||!pw->pw_uid||!pw->pw_gid)return 3;
    uid_t uid=pw->pw_uid;gid_t gid=pw->pw_gid;
    struct group *gr=getgrnam("rrupdate");
    if(!gr||gr->gr_gid!=gid)return 3;
    int conf=open_dir(AT_FDCWD,CONF),store=-1,tmp=-1,protected=-1,rc=3;
    if(!dir_ok(conf,0,gid,0750))goto done;
    store=open_dir(conf,"store");
    if(!dir_ok(store,0,0,0700))goto done;
    tmp=open_dir(AT_FDCWD,TMP);
    struct statfs fs;
    if(!dir_ok(tmp,0,0,01777)||fstatfs(tmp,&fs)||fs.f_type!=TMPFS_MAGIC)goto done;
    if(provision(tmp,"rr-update-protected",0,0))goto done;
    protected=open_dir(tmp,"rr-update-protected");
    if(!dir_ok(protected,0,0,0700))goto done;
    // Do not remove stale locks or capture in the same boot.
    if(!absent(protected,".service-lock")||!absent(protected,".lock")){rc=6;goto done;}
    if(provision(tmp,"rr-update-work",uid,gid))goto done;
    rc=0;
done:
    if(protected>=0)close(protected);
    if(tmp>=0)close(tmp);
    if(store>=0)close(store);
    if(conf>=0)close(conf);
    return rc;
}
