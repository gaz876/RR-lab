/* Independent root-only installation gate candidate, outside the package.
 * Exclusive durable hold/check and explicit owner-reviewed archive.
 * This is a filesystem primitive, not an installer or evidence verifier.
 * Any existing entry blocks services, including interrupted writes.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include <dirent.h>
#include <sys/file.h>
#include <sys/syscall.h>
#include <stdio.h>
#define PARENT "/etc"
#define MARK "rr-install-in-progress"
#define RECORD "transaction.sha256"
#define REVIEW "release.review"
#define HISTORY "rr-install-history"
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
static int exact_entries(int m,int release){
    int copy=dup(m), count=0, ok=1;
    if(copy<0)return 0;
    DIR *dir=fdopendir(copy);
    if(!dir){close(copy);return 0;}
    struct dirent *e;
    errno=0;
    while((e=readdir(dir))){
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        if(strcmp(e->d_name,RECORD)&&(!release||strcmp(e->d_name,REVIEW))){ok=0;break;}
        if(++count>(release?2:1)){ok=0;break;}
    }
    if(errno)ok=0;
    if(closedir(dir))ok=0;
    return ok&&count==(release?2:1);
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
static int verify_file(int m,const char *name,const char *expected,size_t len,int sync){
    if(len>256)return 0;
    int f=openat(m,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(f<0)return 0;
    struct stat s;
    char buf[257];
    size_t n=0;
    int ok=0;
    if(fstat(f,&s)||!S_ISREG(s.st_mode)||s.st_uid||s.st_gid||s.st_nlink!=1||(s.st_mode&07777)!=0600||s.st_size!=(off_t)len)goto out;
    while(n<sizeof(buf)){
        ssize_t z=read(f,buf+n,sizeof(buf)-n);
        if(z<0&&errno==EINTR)continue;
        if(z<0)goto out;
        if(!z)break;
        n+=(size_t)z;
    }
    ok=n==len&&!memcmp(buf,expected,len);
    if(ok&&sync&&fsync(f))ok=0;
out:
    if(close(f))ok=0;
    return ok;
}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc<3||!token_ok(argv[2]))return 2;
    int hold=!strcmp(argv[1],"--hold"),release=!strcmp(argv[1],"--archive");
    if((!release&&argc!=3)||(release&&argc!=5))return 2;
    if(!hold&&!release&&strcmp(argv[1],"--check"))return 2;
    char review[256];int review_len=0;
    if(release){
        if(!token_ok(argv[4])||(strcmp(argv[3],"installed")&&strcmp(argv[3],"abandoned")&&strcmp(argv[3],"rolled-back")))return 2;
        review_len=snprintf(review,sizeof(review),"rr-install-release-v1 %s %s %s\n",argv[2],argv[3],argv[4]);
        if(review_len<=0||(size_t)review_len>=sizeof(review))return 2;
    }
    char expected[65];
    memcpy(expected,argv[2],64);expected[64]='\n';
    umask(077);
    int d=open(PARENT,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(d<0)return 3;
    int rc=3,m=-1,f=-1,h=-1,session=-1;
    if(!safe_dir(d,0755))goto done;
    /* Archive may not run concurrently with a cooperating installation session.
     * Always take session lock before the short /etc metadata lock. */
    if(release){
        session=openat(d,"rr-install-journal",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(!safe_dir(session,0700))goto done;
        if(flock(session,LOCK_EX|LOCK_NB)){if(errno==EWOULDBLOCK)rc=6;goto done;}
    }
    if(flock(d,LOCK_EX|LOCK_NB))goto done;
    // Trusted root callers must additionally serialize all service/manager operations.
    if(hold||release){
        h=openat(d,HISTORY,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(h<0){if(release||errno!=ENOENT)goto done;}
        else{
            struct stat old;
            if(!safe_dir(h,0700))goto done;
            if(!fstatat(h,argv[2],&old,AT_SYMLINK_NOFOLLOW)){rc=6;goto done;}
            if(errno!=ENOENT)goto done;
        }
    }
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
    if(!exact_entries(m,release)||!verify_file(m,RECORD,expected,sizeof(expected),release))goto done;
    if(release){
        // The preexisting root-only review record is explicit owner authorization.
        // Its evidence digest must be verified by the independent caller, not here.
        // Never create a receipt, overwrite history or fall back to plain rename.
        if(!verify_file(m,REVIEW,review,(size_t)review_len,1)||fsync(m)||fsync(h)||fsync(d))goto done;
#ifdef SYS_renameat2
        if(syscall(SYS_renameat2,d,MARK,h,argv[2],1U)){if(errno==EEXIST)rc=6;goto done;}
        // Rename is the commit boundary. A sync failure afterwards is ambiguous.
        // Receipt was durable before publication; caller must inspect both paths.
        if(fsync(h)||fsync(d))goto done;
#else
        goto done;
#endif
    }
    rc=0;
done:
    if(f>=0)close(f);
    if(m>=0)close(m);
    if(h>=0)close(h);
    close(d);
    if(session>=0)close(session);
    return rc;
}
