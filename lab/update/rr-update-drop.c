/* Fixed root-only launcher; never setuid, never accepts a command/path. */
#define _GNU_SOURCE
#include <unistd.h>
#include <sys/types.h>
#include <sys/resource.h>
#include <sys/prctl.h>
#include <pwd.h>
#include <grp.h>
#include <string.h>
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=11)return 2;
    for(int i=1;i<argc;i++)if(!argv[i][0]||strlen(argv[i])>64)return 2;
    struct passwd *pw=getpwnam("rrupdate");
    if(!pw||!pw->pw_uid||!pw->pw_gid)return 3;
    uid_t u=pw->pw_uid;gid_t g=pw->pw_gid;
    struct group *gr=getgrnam("rrupdate");
    if(!gr||gr->gr_gid!=g)return 3;
    struct rlimit lim;
    if(getrlimit(RLIMIT_NOFILE,&lim)||lim.rlim_max>1048576)return 3;
    for(rlim_t i=3;i<lim.rlim_max;i++)close((int)i);
    if(chdir("/")||setgroups(0,0)||setresgid(g,g,g)||setresuid(u,u,u))return 3;
    uid_t ur,ue,us;gid_t grr,ge,gs;
    if(getresuid(&ur,&ue,&us)||getresgid(&grr,&ge,&gs)||ur!=u||ue!=u||us!=u||
       grr!=g||ge!=g||gs!=g||getgroups(0,0)!=0||prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0))return 3;
    char *args[14]={"/bin/sh","/usr/libexec/rr-diagnostics-v3/lab/update/acquire.sh","--acquire"};
    for(int i=1;i<argc;i++)args[i+2]=argv[i];
    char *env[]={"PATH=/usr/sbin:/usr/bin:/sbin:/bin","LC_ALL=C","HOME=/tmp",0};
    execve(args[0],args,env);return 3;
}
