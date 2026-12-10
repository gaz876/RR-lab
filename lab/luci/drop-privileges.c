/* Linux/OpenWrt lab helper. Root caller only, never install setuid.
 * Execute exactly the fixed cache collector under the dedicated account.
 */
#define _GNU_SOURCE
#include <unistd.h>
#include <sys/types.h>
#include <sys/resource.h>
#include <sys/prctl.h>
#include <pwd.h>
#include <grp.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (getuid() != 0 || geteuid() != 0) return 2;
    int send = argc == 2 && strcmp(argv[1], "--send-snapshot") == 0;
    if (argc != 1 && !send) return 2;
    struct passwd *pw = getpwnam("rrdiag");
    if (!pw || pw->pw_uid == 0 || pw->pw_gid == 0) return 3;
    uid_t uid = pw->pw_uid;
    gid_t gid = pw->pw_gid;
    struct group *gr = getgrnam("rrdiag");
    if (!gr || gr->gr_gid != gid) return 3;
    if (chdir("/") || setgroups(0, NULL) ||
        setresgid(gid,gid,gid) || setresuid(uid,uid,uid)) return 3;
    uid_t r,e,s;
    gid_t rg,eg,sg;
    if (getresuid(&r,&e,&s) || getresgid(&rg,&eg,&sg) ||
        r!=uid || e!=uid || s!=uid || rg!=gid || eg!=gid || sg!=gid ||
        getgroups(0,NULL)!=0) return 3;
    if (prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0)) return 3;
    /* Do not leak inherited privileged file descriptors to the collector.
     * The owner launcher must configure a bounded RLIMIT_NOFILE. */
    struct rlimit lim;
    if (getrlimit(RLIMIT_NOFILE,&lim) || lim.rlim_max>1048576) return 3;
    for (rlim_t fd=3;fd<lim.rlim_max;fd++) close((int)fd);
    char *const args[] = {"/bin/sh","/usr/libexec/rr-diagnostics-v3/lab/luci/collect-unprivileged.sh",NULL};
    char *const env[] = {"PATH=/usr/sbin:/usr/bin:/sbin:/bin","LC_ALL=C","HOME=/tmp",NULL};
    char *const transport[] = {"/bin/sh","/usr/libexec/rr-diagnostics-v3/lab/snapshot-v3/send-snapshot.sh","--snapshot",NULL};
    if (send) execve(transport[0],transport,env);
    else execve(args[0],args,env);
    return 3;
}
