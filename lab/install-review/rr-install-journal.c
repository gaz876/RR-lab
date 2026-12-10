/* Independent native journal candidate. Root-only, no execution or gate clear.
 * Records attest caller intent, not the truth of native manager or service state.
 * All writers must cooperate with the installation supervisor. No live usage.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/syscall.h>
#include <fcntl.h>
#include <unistd.h>
#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#define PARENT "/etc"
#define GATE "rr-install-in-progress"
#define JOURNAL "rr-install-journal"
#define HISTORY "rr-install-history"
#define REVIEW "release.review"
#define RECORD "transaction.sha256"
#define NEXT ".next"
#define NPHASE 6
#define CAP 192
static const char *const phases[NPHASE]={"prepared","stop_started","services_stopped","manager_started","manager_finished","health_verified"};
static const char *const names[NPHASE]={"00-prepared","01-stop-started","02-services-stopped","03-manager-started","04-manager-finished","05-health-verified"};
static int token_ok(const char *s){
    if(strlen(s)!=64)return 0;
    int nonzero=0;
    for(size_t i=0;i<64;i++){
        if(!((s[i]>='a'&&s[i]<='f')||(s[i]>='0'&&s[i]<='9')))return 0;
        if(s[i]!='0')nonzero=1;
    }
    return nonzero;
}
static int dir_ok(int f,mode_t mode){
    struct stat s;
    return f>=0&&!fstat(f,&s)&&S_ISDIR(s.st_mode)&&!s.st_uid&&!s.st_gid&&(s.st_mode&07777)==mode;
}
static int subdir(int p,const char *name){
    return openat(p,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
}
static int read_file(int d,const char *name,char *b,size_t cap){
    int f=openat(d,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(f<0)return -1;
    struct stat s;
    int rc=-1;
    size_t n=0;
    if(fstat(f,&s)||!S_ISREG(s.st_mode)||s.st_uid||s.st_gid||s.st_nlink!=1||(s.st_mode&07777)!=0600||s.st_size<=0||(size_t)s.st_size>=cap)goto out;
    while(n<cap){
        ssize_t z=read(f,b+n,cap-n);
        if(z<0&&errno==EINTR)continue;
        if(z<0)goto out;
        if(!z)break;
        n+=(size_t)z;
    }
    if(n==(size_t)s.st_size)rc=(int)n;
out:
    if(close(f))rc=-1;
    return rc;
}
static int write_all(int f,const char *p,size_t n){
    while(n){
        ssize_t z=write(f,p,n);
        if(z<0&&errno==EINTR)continue;
        if(z<=0)return 0;
        p+=z;n-=(size_t)z;
    }
    return 1;
}
/* Returns mask of exactly recognized names. Unknown entry fails closed. */
static int mask_entries(int d,const char *const *allow,int len){
    int copy=openat(d,".",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC),mask=0;
    if(copy<0)return -1;
    DIR *dir=fdopendir(copy);
    if(!dir){close(copy);return -1;}
    struct dirent *e;
    errno=0;
    while((e=readdir(dir))){
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        int i;
        for(i=0;i<len;i++)if(!strcmp(e->d_name,allow[i]))break;
        if(i==len||(mask&(1<<i))){mask=-1;break;}
        mask|=1<<i;
    }
    if(errno)mask=-1;
    if(closedir(dir))mask=-1;
    return mask;
}
static int gate_ok(int g,const char *token){
    const char *const allow[]={RECORD};
    char expected[66],actual[CAP];
    int n=snprintf(expected,sizeof(expected),"%s\n",token);
    return dir_ok(g,0700)&&n==65&&mask_entries(g,allow,1)==1&&read_file(g,RECORD,actual,sizeof(actual))==n&&!memcmp(actual,expected,(size_t)n);
}
static int record(char b[CAP],const char *token,int phase,int update,int diag){
    int n=snprintf(b,CAP,"rr-install-journal-v2 %s %s %d %d\n",token,phases[phase],update,diag);
    return n>0&&n<CAP?n:-1;
}
/* Prior service state is fixed by the first immutable record. */
static int scan(int j,const char *token,int *update,int *diag){
    int mask=mask_entries(j,names,NPHASE),count=0;
    if(mask<=0)return -1;
    while(count<NPHASE&&(mask&(1<<count)))count++;
    if(mask!=((1<<count)-1))return -1;
    char actual[CAP],expected[CAP];
    int n=read_file(j,names[0],actual,sizeof(actual)),matched=0;
    if(n<0)return -1;
    for(int u=0;u<=1;u++)for(int d=0;d<=1;d++){
        int z=record(expected,token,0,u,d);
        if(z==n&&!memcmp(actual,expected,(size_t)n)){*update=u;*diag=d;matched=1;}
    }
    if(!matched)return -1;
    for(int i=1;i<count;i++){
        int z=record(expected,token,i,*update,*diag);
        n=read_file(j,names[i],actual,sizeof(actual));
        if(z<0||n!=z||memcmp(actual,expected,(size_t)z))return -1;
    }
    return count;
}
static int publish(int j,const char *token,int phase,int update,int diag){
    char b[CAP];
    int n=record(b,token,phase,update,diag);
    if(n<0)return 0;
    int f=openat(j,NEXT,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(f<0)return 0;
    /* checkpoint-created */
    int ok=write_all(f,b,(size_t)n)&&!fsync(f);
    if(close(f))ok=0;
    if(!ok||fsync(j))return 0;
    /* checkpoint-prepared */
#ifdef SYS_renameat2
    if(syscall(SYS_renameat2,j,NEXT,j,names[phase],1U))return 0;
    /* checkpoint-published */
    return !fsync(j);
#else
    return 0;
#endif
}
/* Archived evidence is read-only. Exact receipt binds outcome and owner
 * evidence digest supplied by caller, but does not prove that evidence true. */
static int archived_ok(int g,const char *token,const char *outcome,const char *evidence){
    const char *const allow[]={RECORD,REVIEW};
    char actual[256],expected[256];
    if(!dir_ok(g,0700)||mask_entries(g,allow,2)!=3)return 0;
    int n=snprintf(expected,sizeof(expected),"%s\n",token);
    if(n!=65||read_file(g,RECORD,actual,sizeof(actual))!=n||memcmp(actual,expected,(size_t)n))return 0;
    n=snprintf(expected,sizeof(expected),"rr-install-release-v1 %s %s %s\n",token,outcome,evidence);
    return n>0&&(size_t)n<sizeof(expected)&&read_file(g,REVIEW,actual,sizeof(actual))==n&&!memcmp(actual,expected,(size_t)n);
}
static int reviewed_phase(int count,const char *outcome){
    if(!strcmp(outcome,"installed"))return count==NPHASE;
    if(!strcmp(outcome,"abandoned"))return count>=1&&count<=3;
    if(!strcmp(outcome,"rolled-back"))return count>=4&&count<=NPHASE;
    return 0;
}
static int bit(const char *s){return !strcmp(s,"0")?0:(!strcmp(s,"1")?1:-1);}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc<3||!token_ok(argv[2]))return 2;
    int prepare=!strcmp(argv[1],"--prepare"),advance=!strcmp(argv[1],"--advance"),status=!strcmp(argv[1],"--status"),archived=!strcmp(argv[1],"--archived-status");
    if((!prepare&&!advance&&!status&&!archived)||(prepare&&argc!=5)||(advance&&argc!=4)||(status&&argc!=3)||(archived&&argc!=5))return 2;
    if(archived&&(!token_ok(argv[4])||(strcmp(argv[3],"installed")&&strcmp(argv[3],"abandoned")&&strcmp(argv[3],"rolled-back"))))return 2;
    int u=-1,v=-1,phase=-1;
    if(prepare){u=bit(argv[3]);v=bit(argv[4]);if(u<0||v<0)return 2;}
    if(advance){
        for(int i=1;i<NPHASE;i++)if(!strcmp(argv[3],phases[i]))phase=i;
        if(phase<0)return 2;
    }
    umask(077);
    int d=open(PARENT,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC),g=-1,h=-1,j=-1,history=-1,rc=3;
    if(!dir_ok(d,0755)||flock(d,LOCK_EX|LOCK_NB))goto out;
    if(archived){
        struct stat st;
        if(!fstatat(d,GATE,&st,AT_SYMLINK_NOFOLLOW)||errno!=ENOENT)goto out;
        history=subdir(d,HISTORY);
        if(!dir_ok(history,0700))goto out;
        g=subdir(history,argv[2]);
        if(!archived_ok(g,argv[2],argv[3],argv[4]))goto out;
    }else{
        g=subdir(d,GATE);
        if(!gate_ok(g,argv[2]))goto out;
    }
    h=subdir(d,JOURNAL);
    if(!dir_ok(h,0700))goto out;
    if(prepare){
        if(mkdirat(h,argv[2],0700)){if(errno==EEXIST)rc=6;goto out;}
        if(fsync(h))goto out;
    }
    j=subdir(h,argv[2]);
    if(!dir_ok(j,0700))goto out;
    if(prepare){
        if(mask_entries(j,names,NPHASE)!=0||!publish(j,argv[2],0,u,v))goto out;
    }else{
        int count=scan(j,argv[2],&u,&v);
        if(count<=0)goto out;
        if(archived){
            if(!reviewed_phase(count,argv[3]))goto out;
            if(printf("archived_review_required %s %s %d %d\n",argv[3],phases[count-1],u,v)<0||fflush(stdout))goto out;
        }else if(status){
            if(printf("%s %d %d\n",phases[count-1],u,v)<0||fflush(stdout))goto out;
        }else if(count!=phase||!publish(j,argv[2],phase,u,v))goto out;
    }
    rc=0;
out:
    if(j>=0)close(j);
    if(h>=0)close(h);
    if(g>=0)close(g);
    if(history>=0)close(history);
    if(d>=0)close(d);
    return rc;
}
