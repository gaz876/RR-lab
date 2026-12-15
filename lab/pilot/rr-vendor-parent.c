/* For the known Routerich parent directories only; never chmod or set ACLs. */
#define _GNU_SOURCE
#include <errno.h>
#include <grp.h>
#include <pwd.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/xattr.h>
#include <unistd.h>

static int root_group_only(void)
{
    struct passwd *p;
    struct group *g;
    int seen_root = 0, seen_group = 0;
    setpwent();
    for (;;) {
        errno = 0;
        p = getpwent();
        if (!p) {
            if (errno && errno != ENOENT) seen_root = 0;
            break;
        }
        if (p->pw_gid != 0 && p->pw_uid != 0) continue;
        if (p->pw_gid != 0 || p->pw_uid != 0 || strcmp(p->pw_name, "root") || seen_root) {
            seen_root = 0;
            break;
        }
        seen_root = 1;
    }
    endpwent();
    if (!seen_root) return 0;
    setgrent();
    for (;;) {
        errno = 0;
        g = getgrent();
        if (!g) {
            if (errno && errno != ENOENT) seen_group = 0;
            break;
        }
        if (g->gr_gid != 0) continue;
        if (seen_group || strcmp(g->gr_name, "root")) {
            seen_group = 0;
            break;
        }
        seen_group = 1;
        for (char **m = g->gr_mem; m && *m; ++m)
            if (strcmp(*m, "root")) { seen_group = 0; break; }
        if (!seen_group) break;
    }
    endgrent();
    return seen_group;
}

int main(int argc, char **argv)
{
    struct stat s;
    if (getuid() != 0 || geteuid() != 0 || argc != 2) return 2;
    const char *path = argv[1];
    if (strcmp(path, "/") && strcmp(path, "/etc") && strcmp(path, "/usr/libexec")) return 2;
    if (lstat(path, &s) || !S_ISDIR(s.st_mode) || s.st_uid != 0 || s.st_gid != 0 ||
        (s.st_mode & 07777) != 0775) return 3;
    /* Mode 775 alone only proves the ACL mask. Refuse any access or inherited ACL. */
    const char *acl[] = {"system.posix_acl_access", "system.posix_acl_default"};
    for (unsigned int i = 0; i < sizeof(acl)/sizeof(acl[0]); ++i)
        if (lgetxattr(path, acl[i], NULL, 0) >= 0 ||
            (errno != ENODATA && errno != EOPNOTSUPP)) return 3;
    return root_group_only() ? 0 : 3;
}
