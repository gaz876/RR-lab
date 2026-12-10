/* Independent root-only installation gate candidate, outside the package.
 * Exclusive durable hold, read-only binding check. No clear or execution.
 * Any existing entry blocks services, including interrupted writes.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include <dirent.h>
#define PARENT "/etc"
#define MARK "rr-install-in-progress"
#define RECORD "transaction.sha256"
static int token_ok(const char *s){
    if(strlen(s)!=64)return 0;
    int nonzero=0;
    for(size_t i=0;i<64;i++){
        if(!((s[i]>='a'&&s[i]<='f')||(s[i]>='0'&&s[i]<='9')))return 0;
        if(s[i]!='0')nonzero=1;
    }
    return nonzero;
}
static int safe_dir(int fd,mode_t mode){
    struct stat s;
    return fd>=0&&!fstat(fd,&s)&&S_ISDIR(s.st_mode)&&!s.st_uid&&!s.st_gid&&(s.st_mode&07777)==mode;
}
static int only_record(int m){
    int copy=dup(m), count=0, ok=1;
    if(copy<0)return 0;
    DIR *dir=fdopendir(copy);
    if(!dir){close(copy);return 0;}
    struct dirent *e;
    errno=0;
    while((e=readdir(dir))){
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        if(strcmp(e->d_name,RECORD)||++count!=1){ok=0;break;}
    }
    if(errno)ok=0;
    if(closedir(dir))ok=0;
    return ok&&count==1;
}
static int write_all(int fd,const char *p,size_t n){
    while(n){
        ssize_t z=write(fd,p,n);
        if(z<0&&errno==EINTR)continue;
        if(z<=0)return 0;
        p+=z;n-=(size_t)z;
    }
    return 1;
}
static int verify_record(int m,const char *expected){
    if(!only_record(m))return 0;
    int f=openat(m,RECORD,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(f<0)return 0;
    struct stat s;
    char buf[66];
    size_t n=0;
    int ok=0;
    if(fstat(f,&s)||!S_ISREG(s.st_mode)||s.st_uid||s.st_gid||s.st_nlink!=1||(s.st_mode&07777)!=0600||s.st_size!=65)goto out;
    while(n<sizeof(buf)){
        ssize_t z=read(f,buf+n,sizeof(buf)-n);
        if(z<0&&errno==EINTR)continue;
        if(z<0)goto out;
        if(!z)break;
        n+=(size_t)z;
    }
    ok=n==65&&!memcmp(buf,expected,65);
out:
    if(close(f))ok=0;
    return ok;
}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=3||!token_ok(argv[2]))return 2;
    int hold=!strcmp(argv[1],"--hold");
    if(!hold&&strcmp(argv[1],"--check"))return 2;
    char expected[65];
    memcpy(expected,argv[2],64);expected[64]='\n';
    umask(077);
    int d=open(PARENT,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(d<0)return 3;
    int rc=3,m=-1,f=-1;
    if(!safe_dir(d,0755))goto done;
    if(hold){
        if(mkdirat(d,MARK,0700)){if(errno==EEXIST)rc=6;goto done;}
        /* Persist the blocking entry BEFORE any transaction record write. */
        if(fsync(d))goto done;
    }
    m=openat(d,MARK,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(!safe_dir(m,0700))goto done;
    if(hold){
        f=openat(m,RECORD,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        if(f<0||!write_all(f,expected,sizeof(expected))||fsync(f))goto done;
        int close_result=close(f);f=-1;
        if(close_result||fsync(m)||fsync(d))goto done;
    }
    if(!verify_record(m,expected))goto done;
    rc=0;
done:
    if(f>=0)close(f);
    if(m>=0)close(m);
    close(d);
    return rc;
}
