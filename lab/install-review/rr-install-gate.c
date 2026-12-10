/* Independent root-only installation gate candidate, outside the package.
 * Creation only. No deletion, install, commands, network or service control.
 * An existing entry of ANY type blocks service start; owner recovery required.
 */
#define _GNU_SOURCE
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#define PARENT "/etc"
#define MARK "rr-install-in-progress"
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=2||strcmp(argv[1],"--hold"))return 2;
    umask(077);
    int d=open(PARENT,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(d<0)return 3;
    struct stat s;
    int rc=3,m=-1;
    if(fstat(d,&s)||s.st_uid||s.st_gid||(s.st_mode&07777)!=0755)goto done;
    // mkdir is exclusive. Never reuse, repair or remove an existing gate.
    if(mkdirat(d,MARK,0700)){if(errno==EEXIST)rc=6;goto done;}
    m=openat(d,MARK,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(m<0||fstat(m,&s)||s.st_uid||s.st_gid||(s.st_mode&07777)!=0700)goto done;
    if(fsync(m)||fsync(d))goto done;
    rc=0;
done:
    if(m>=0)close(m);
    close(d);
    return rc;
}
