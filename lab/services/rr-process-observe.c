/* Positive, name-only procfs evidence. Never a procd or health verdict. */
#define _GNU_SOURCE
#include <dirent.h>
#include <fcntl.h>
#include <linux/magic.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/vfs.h>
#include <unistd.h>

static int procfs(int fd)
{
    struct statfs s;
    return fstatfs(fd, &s) == 0 && s.f_type == PROC_SUPER_MAGIC;
}

int main(int argc, char **argv)
{
    (void)argv;
    if (argc != 1 || getuid() == 0 || geteuid() != getuid() ||
        getegid() != getgid() || prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) return 2;
    int fd = open("/proc", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0 || !procfs(fd)) return 3;
    DIR *dir = fdopendir(fd);
    if (!dir) return 3;
    const char *names[] = {"dnsmasq\n", "nfqws2\n", "sing-box\n", "tailscaled\n", "xray\n"};
    struct dirent *entry;
    unsigned bits = 0;
    for (unsigned i = 0; i < 2048 && (entry = readdir(dir)); i++) {
        const char *pid = entry->d_name;
        size_t n = strspn(pid, "0123456789");
        if (!n || n > 10 || pid[n]) continue;
        int p = openat(fd, pid, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        if (p < 0) continue;
        int c = procfs(p) ? openat(p, "comm", O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK) : -1;
        close(p);
        if (c < 0) continue;
        char buf[17];
        ssize_t size = procfs(c) ? read(c, buf, sizeof(buf)) : -1;
        close(c);
        if (size <= 0 || (size_t)size >= sizeof(buf)) continue;
        for (unsigned j = 0; j < sizeof(names)/sizeof(names[0]); j++)
            if ((size_t)size == strlen(names[j]) && !memcmp(buf, names[j], (size_t)size)) bits |= 1U << j;
        if (bits == 31) break;
    }
    closedir(dir);
    return printf("%u\n", bits) < 0 ? 3 : 0;
}
