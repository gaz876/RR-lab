/* Fixed-path root-only copy primitive. No network, exec, install, or ready marker.
 * Persisted .pending is NOT authorized for installation. Caller must reverify
 * signatures and digest from root private capture first; durable floor later.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <sys/types.h>
#include <fcntl.h>
#include <unistd.h>
#include <pwd.h>
#include <dirent.h>
#include <errno.h>
#include <stdint.h>
#include <string.h>
#include <signal.h>
#include <stdlib.h>

#define TMP "/tmp"
#define CONF "/etc/rr-update"
#define WORK "rr-update-work"
#define PROTECTED "rr-update-protected"
static const char *names[]={"manifest.txt","manifest.sig","package.bin"};
static const size_t caps[]={2048,512,2097152};
static int dir_ok(int fd,uid_t uid,gid_t gid,mode_t mode){
    struct stat s;
    return fd>=0&&!fstat(fd,&s)&&S_ISDIR(s.st_mode)&&s.st_uid==uid&&s.st_gid==gid&&(s.st_mode&07777)==mode;
}
static int open_dir(int parent,const char *name,uid_t uid,gid_t gid,mode_t mode){
    int fd=openat(parent,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(!dir_ok(fd,uid,gid,mode)){if(fd>=0)close(fd);return -1;}
    return fd;
}
static int absent(int fd,const char *name){
    struct stat s;
    return fstatat(fd,name,&s,AT_SYMLINK_NOFOLLOW)<0&&errno==ENOENT;
}
static int allowed(int conf,gid_t gid){
    if(!absent(conf,".enabled-next")||!absent(conf,".policy-value"))return 0;
    int fd=openat(conf,"enabled",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    struct stat s;char b[3];int ok=0;
    if(fd>=0&&!fstat(fd,&s)&&S_ISREG(s.st_mode)&&s.st_uid==0&&s.st_gid==gid&&
       (s.st_mode&07777)==0640&&s.st_nlink==1&&s.st_size==2&&read(fd,b,3)==2&&b[0]=='1'&&b[1]=='\n')ok=1;
    if(fd>=0)close(fd);
    return ok;
}
static int exact_files(int fd){
    int copy=dup(fd);if(copy<0)return 0;
    DIR *d=fdopendir(copy);if(!d){close(copy);return 0;}
    unsigned seen=0;int ok=1;
    struct dirent *e;
    errno=0;
    while((e=readdir(d))){
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        unsigned i;
        for(i=0;i<3;i++)if(!strcmp(names[i],e->d_name))break;
        if(i==3||(seen&(1u<<i))){ok=0;break;}
        seen|=1u<<i;
    }
    if(errno)ok=0;
    closedir(d);return ok&&seen==7;
}
static int safe_file(struct stat *s,uid_t uid,gid_t gid,size_t cap){
    return S_ISREG(s->st_mode)&&s->st_uid==uid&&s->st_gid==gid&&(s->st_mode&07777)==0600&&
        s->st_nlink==1&&s->st_size>0&&(uintmax_t)s->st_size<=cap;
}
static int copy_one(int from,int to,unsigned i,uid_t uid,gid_t gid,int durable){
    int src=-1,dst=-1,ok=0;struct stat before,after;
    unsigned char buf[16384];size_t total=0;
    src=openat(from,names[i],O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(src<0||fstat(src,&before)||!safe_file(&before,uid,gid,caps[i]))goto done;
    dst=openat(to,names[i],O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(dst<0||fchown(dst,0,0)||fchmod(dst,0600))goto done;
    for(;;){
        ssize_t n=read(src,buf,sizeof(buf));
        if(n<0){if(errno==EINTR)continue;goto done;}
        if(!n)break;
        if((size_t)n>caps[i]-total||total+(size_t)n>(size_t)before.st_size)goto done;
        size_t pos=0;
        while(pos<(size_t)n){
            ssize_t w=write(dst,buf+pos,(size_t)n-pos);
            if(w<0&&errno==EINTR)continue;
            if(w<=0)goto done;
            pos+=(size_t)w;
        }
        total+=(size_t)n;
    }
    if(total!=(size_t)before.st_size||fstat(src,&after)||!safe_file(&after,uid,gid,caps[i])||
        before.st_size!=after.st_size||before.st_mtim.tv_sec!=after.st_mtim.tv_sec||before.st_mtim.tv_nsec!=after.st_mtim.tv_nsec||
        before.st_ctim.tv_sec!=after.st_ctim.tv_sec||before.st_ctim.tv_nsec!=after.st_ctim.tv_nsec)goto done;
    if(durable&&fsync(dst))goto done;
    ok=1;
done:
    if(src>=0)close(src);
    if(dst>=0&&close(dst))ok=0;
    return ok;
}
int main(int argc,char **argv){
    if(getuid()!=0||geteuid()!=0||argc!=2)return 2;
    int durable=!strcmp(argv[1],"--persist");
    if(!durable&&strcmp(argv[1],"--capture"))return 2;
    umask(077);
    struct passwd *pw=getpwnam("rrupdate");
    if(!pw||!pw->pw_uid||!pw->pw_gid)return 2;
    uid_t uid=pw->pw_uid;gid_t gid=pw->pw_gid;
    signal(SIGALRM,SIG_DFL);
    sigset_t set;sigemptyset(&set);sigaddset(&set,SIGALRM);sigprocmask(SIG_UNBLOCK,&set,NULL);alarm(15);
    int tmp=-1,conf=-1,work=-1,protected=-1,store=-1,from=-1,to=-1,rc=3;
    tmp=open_dir(AT_FDCWD,TMP,0,0,01777);
    conf=open_dir(AT_FDCWD,CONF,0,gid,0750);
    if(tmp<0||conf<0||!allowed(conf,gid))goto out;
    protected=open_dir(tmp,PROTECTED,0,0,0700);
    if(protected<0)goto out;
    if(durable){
        store=open_dir(conf,"store",0,0,0700);
        if(store<0||!absent(store,"ready")||!absent(store,".pending"))goto out;
        from=open_dir(protected,"capture",0,0,0700);
    }else{
        work=open_dir(tmp,WORK,uid,gid,0700);
        if(work<0)goto out;
        from=open_dir(work,"candidate",uid,gid,0700);
    }
    if(from<0||!exact_files(from))goto out;
    int parent=durable?store:protected;
    const char *name=durable?".pending":"capture";
    if(mkdirat(parent,name,0700))goto out;
    to=openat(parent,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(to<0||fchown(to,0,0)||fchmod(to,0700)||!dir_ok(to,0,0,0700))goto out;
    if(durable&&fsync(parent))goto out;
    for(unsigned i=0;i<3;i++)if(!copy_one(from,to,i,durable?0:uid,durable?0:gid,durable))goto out;
    if(!exact_files(to)||!allowed(conf,gid))goto out;
    if(durable&&(fsync(to)||fsync(parent)))goto out;
    rc=0;
out:
    if(to>=0)close(to);
    if(from>=0)close(from);
    if(store>=0)close(store);
    if(protected>=0)close(protected);
    if(work>=0)close(work);
    if(conf>=0)close(conf);
    if(tmp>=0)close(tmp);
    alarm(0);return rc;
}
