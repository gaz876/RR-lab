/* Fixed signed-time HTTPS transport. Root entry, permanent privilege drop
 * before libcurl initialization. Only owner-selected workers.dev host + nonce.
 * No arbitrary URL, redirects, proxy, credentials, or clock modification. */
#define _GNU_SOURCE
#include <curl/curl.h>
#include <sys/types.h>
#include <sys/resource.h>
#include <sys/prctl.h>
#include <unistd.h>
#include <pwd.h>
#include <grp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <strings.h>
#define CA "/etc/ssl/certs/ca-certificates.crt"
struct response { unsigned char data[256]; size_t n,headers; };
static int label(const char *s,size_t n){
    if(!n||n>63||s[0]=='-'||s[n-1]=='-')return 0;
    for(size_t i=0;i<n;i++)if(!((s[i]>='a'&&s[i]<='z')||(s[i]>='0'&&s[i]<='9')||s[i]=='-'))return 0;
    return 1;
}
static int host_ok(const char *s){
    const char *dot=strchr(s,'.');
    if(!dot||!label(s,(size_t)(dot-s)))return 0;
    const char *next=strchr(dot+1,'.');
    return next&&label(dot+1,(size_t)(next-dot-1))&&!strcmp(next,".workers.dev");
}
static int nonce_ok(const char *s){
    if(strlen(s)!=64)return 0;
    for(size_t i=0;i<64;i++)if(!((s[i]>='a'&&s[i]<='f')||(s[i]>='0'&&s[i]<='9')))return 0;
    return 1;
}
static size_t body(char *p,size_t a,size_t b,void *v){
    struct response *r=v;
    if(a&&b>SIZE_MAX/a)return 0;
    size_t n=a*b;
    if(n>sizeof(r->data)-r->n)return 0;
    memcpy(r->data+r->n,p,n);r->n+=n;return n;
}
static size_t header(char *p,size_t a,size_t b,void *v){
    struct response *r=v;
    if(a&&b>SIZE_MAX/a)return 0;
    size_t n=a*b;
    if(n>8192-r->headers)return 0;
    r->headers+=n;
    if(n>=17&&!strncasecmp(p,"Content-Encoding:",17))return 0;
    return n;
}
static int drop(void){
    struct passwd *pw=getpwnam("rrupdate");
    if(!pw||!pw->pw_uid||!pw->pw_gid)return 0;
    uid_t u=pw->pw_uid;gid_t g=pw->pw_gid;
    struct group *gr=getgrnam("rrupdate");
    if(!gr||gr->gr_gid!=g)return 0;
    struct rlimit lim;
    if(getrlimit(RLIMIT_NOFILE,&lim)||lim.rlim_max>1048576)return 0;
    for(rlim_t i=3;i<lim.rlim_max;i++)close((int)i);
    if(chdir("/")||setgroups(0,NULL)||setresgid(g,g,g)||setresuid(u,u,u))return 0;
    uid_t ur,ue,us;gid_t rg,ge,gs;
    return !getresuid(&ur,&ue,&us)&&!getresgid(&rg,&ge,&gs)&&ur==u&&ue==u&&us==u&&rg==g&&ge==g&&gs==g&&
        getgroups(0,NULL)==0&&!prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0);
}
int main(int argc,char **argv){
    if(getuid()||geteuid()||argc!=3||!host_ok(argv[1])||!nonce_ok(argv[2]))return 2;
    char url[256];
    int len=snprintf(url,sizeof(url),"https://%s/v1/time/%s",argv[1],argv[2]);
    if(len<0||(size_t)len>=sizeof(url))return 2;
    sigset_t set;
    if(sigemptyset(&set)||sigaddset(&set,SIGALRM)||sigprocmask(SIG_UNBLOCK,&set,NULL)||signal(SIGALRM,SIG_DFL)==SIG_ERR)return 3;
    alarm(3);
    if(!drop())return 3;
#ifndef RR_FIXTURE_TLS
    if(clearenv())return 3;
#endif
    if(curl_global_init(CURL_GLOBAL_DEFAULT)!=CURLE_OK)return 3;
    CURL *c=curl_easy_init();
    struct curl_slist *headers=NULL;
#ifdef RR_FIXTURE_TLS
    struct curl_slist *connects=NULL;
#endif
    struct response r={0};long status=0;int rc=3;
    if(!c)goto done;
#define OPT(k,v) do{if(curl_easy_setopt(c,k,v)!=CURLE_OK)goto done;}while(0)
    headers=curl_slist_append(NULL,"Accept-Encoding: identity");
    if(!headers)goto done;
    OPT(CURLOPT_HTTPHEADER,headers);OPT(CURLOPT_URL,url);
    OPT(CURLOPT_USERAGENT,"rr-time-native/1");
    OPT(CURLOPT_PROXY,"");OPT(CURLOPT_NOPROXY,"*");
    OPT(CURLOPT_NETRC,(long)CURL_NETRC_IGNORED);
    OPT(CURLOPT_PROTOCOLS_STR,"https");OPT(CURLOPT_FOLLOWLOCATION,0L);
    OPT(CURLOPT_SSL_VERIFYPEER,1L);OPT(CURLOPT_SSL_VERIFYHOST,2L);OPT(CURLOPT_CAINFO,CA);
    OPT(CURLOPT_NOSIGNAL,1L);OPT(CURLOPT_CONNECTTIMEOUT_MS,1200L);OPT(CURLOPT_TIMEOUT_MS,1800L);
    OPT(CURLOPT_HTTP_CONTENT_DECODING,0L);OPT(CURLOPT_MAXFILESIZE_LARGE,(curl_off_t)256);
    OPT(CURLOPT_WRITEFUNCTION,body);OPT(CURLOPT_WRITEDATA,&r);
    OPT(CURLOPT_HEADERFUNCTION,header);OPT(CURLOPT_HEADERDATA,&r);
#ifdef RR_FIXTURE_TLS
    const char *port=getenv("RR_TEST_PORT"),*ca=getenv("RR_TEST_CA");char route[256];
    if(!port||strlen(port)>5||!ca||!*ca)goto done;
    for(const char *p=port;*p;p++)if(*p<'0'||*p>'9')goto done;
    snprintf(route,sizeof(route),"%s:443:127.0.0.1:%s",argv[1],port);
    connects=curl_slist_append(NULL,route);if(!connects)goto done;
    OPT(CURLOPT_CONNECT_TO,connects);OPT(CURLOPT_CAINFO,ca);
#endif
    if(curl_easy_perform(c)!=CURLE_OK||curl_easy_getinfo(c,CURLINFO_RESPONSE_CODE,&status)!=CURLE_OK||status!=200||!r.n)goto done;
    if(fwrite(r.data,1,r.n,stdout)!=r.n||fflush(stdout)||ferror(stdout))goto done;
    rc=0;
done:
#ifdef RR_FIXTURE_TLS
    curl_slist_free_all(connects);
#endif
    curl_slist_free_all(headers);if(c)curl_easy_cleanup(c);curl_global_cleanup();alarm(0);return rc;
#undef OPT
}
