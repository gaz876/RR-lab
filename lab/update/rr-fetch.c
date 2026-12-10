/* RR-11 native, non-root, fixed GitHub HTTPS transport candidate.
 * stdout is binary response ONLY; caller must discard it on nonzero exit.
 * No installer, keys, arbitrary URLs, file paths, or shell execution.
 */
#define _POSIX_C_SOURCE 200809L
#include <curl/curl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdint.h>
#include <unistd.h>
#include <signal.h>
#include <limits.h>

#define API "https://api.github.com/repos/gaz876/rr-diagnostics-releases"
#define CDN "https://release-assets.githubusercontent.com/"
#define MAX_ASSET 2097152u
#define MAX_META 65536u
#define MAX_HEADERS 16384u
#define MAX_URL 8192u
#define MAX_REDIRECT_BODY 8192u
#define CA_BUNDLE "/etc/ssl/certs/ca-certificates.crt"

struct response {
    size_t limit, bytes, headers, discarded;
    long status;
    int ended, have_length, have_encoding, have_location;
    char location[MAX_URL+1];
};
static int decimal(const char *s, uint64_t max, uint64_t *value) {
    uint64_t n=0;
    if(!s||!*s||(*s=='0'&&s[1]))return 0;
    for(;*s;s++){
        unsigned digit=(unsigned char)*s-'0';
        if(digit>9||digit>max||n>(max-digit)/10)return 0;
        n=n*10+digit;
    }
    *value=n;return 1;
}
static int safe_cdn(const char *s) {
    size_t n=strlen(s), prefix=sizeof(CDN)-1;
    if(n<=prefix||n>MAX_URL||strncmp(s,CDN,prefix)||s[prefix]=='/')return 0;
    for(size_t i=prefix;i<n;i++){
        unsigned char c=(unsigned char)s[i];
        if(c<=32||c>=127||c=='\\'||c=='#'||c=='"'||c=='\'')return 0;
    }
    return 1;
}
static size_t headers_cb(char *ptr,size_t size,size_t nmemb,void *arg) {
    struct response *r=arg;
    if(size&&nmemb>SIZE_MAX/size)return 0;
    size_t n=size*nmemb;
    if(!n||n>MAX_HEADERS-r->headers)return 0;
    r->headers+=n;
    if(r->ended)return 0; /* no trailers, second header block or interim response */
    if(n>=12&&!memcmp(ptr,"HTTP/1.1 ",9)){
        if(r->status||ptr[9]<'0'||ptr[9]>'9'||ptr[10]<'0'||ptr[10]>'9'||ptr[11]<'0'||ptr[11]>'9')return 0;
        r->status=(ptr[9]-'0')*100+(ptr[10]-'0')*10+(ptr[11]-'0');
        if(r->status!=200&&r->status!=302)return 0;
        return n;
    }
    if(!r->status)return 0;
    if(n==2&&ptr[0]=='\r'&&ptr[1]=='\n'){r->ended=1;return n;}
    if(n<3||ptr[0]==' '||ptr[0]=='\t'||ptr[n-2]!='\r'||ptr[n-1]!='\n')return 0;
    char *colon=memchr(ptr,':',n-2);
    if(!colon)return 0;
    size_t k=(size_t)(colon-ptr);
    char *v=colon+1,*end=ptr+n-2;
    while(v<end&&(*v==' '||*v=='\t'))v++;
    while(end>v&&(end[-1]==' '||end[-1]=='\t'))end--;
    size_t len=(size_t)(end-v);
    if(memchr(v,'\0',len))return 0;
    if(k==8&&!strncasecmp(ptr,"Location",8)){
        if(r->have_location++||!len||len>MAX_URL)return 0;
        memcpy(r->location,v,len);r->location[len]=0;
    }else if(k==16&&!strncasecmp(ptr,"Content-Encoding",16)){
        if(r->have_encoding++||len!=8||strncasecmp(v,"identity",8))return 0;
    }else if(k==14&&!strncasecmp(ptr,"Content-Length",14)){
        char buf[24];uint64_t value;
        if(r->have_length++||!len||len>=sizeof(buf))return 0;
        memcpy(buf,v,len);buf[len]=0;
        if(!decimal(buf,r->status==200?r->limit:MAX_REDIRECT_BODY,&value))return 0;
    }
    return n;
}
static size_t body_cb(char *ptr,size_t size,size_t nmemb,void *arg) {
    struct response *r=arg;
    if(size&&nmemb>SIZE_MAX/size)return 0;
    size_t n=size*nmemb;
    if(!r->ended)return 0;
    if(r->status==302){
        if(n>MAX_REDIRECT_BODY-r->discarded)return 0;
        r->discarded+=n;return n;
    }
    if(r->status!=200||n>r->limit-r->bytes)return 0;
    if(fwrite(ptr,1,n,stdout)!=n)return 0;
    r->bytes+=n;return n;
}
static int request(const char *url,int api,int asset,size_t limit,struct response *r) {
    CURL *c=curl_easy_init();
    struct curl_slist *headers=NULL;
#ifdef RR_FIXTURE_TLS
    struct curl_slist *connects=NULL;
#endif
    long code=0;
    int ok=0;
    if(!c)return 0;
    memset(r,0,sizeof(*r));r->limit=limit;
#define OPT(k,v) do {if(curl_easy_setopt(c,k,v)!=CURLE_OK)goto done;}while(0)
#define HDR(v) do {struct curl_slist *next=curl_slist_append(headers,v);if(!next)goto done;headers=next;}while(0)
    HDR("Accept-Encoding: identity");
    HDR(asset?"Accept: application/octet-stream":"Accept: application/vnd.github+json");
    if(api)HDR("X-GitHub-Api-Version: 2026-03-10");
    OPT(CURLOPT_HTTPHEADER,headers);
    OPT(CURLOPT_URL,url);
    OPT(CURLOPT_USERAGENT,"rr-update-native/1");
    OPT(CURLOPT_PROXY,"");
    OPT(CURLOPT_NOPROXY,"*");
    OPT(CURLOPT_NETRC,(long)CURL_NETRC_IGNORED);
    OPT(CURLOPT_PROTOCOLS_STR,"https");
    OPT(CURLOPT_REDIR_PROTOCOLS_STR,"https");
    OPT(CURLOPT_FOLLOWLOCATION,0L);
    OPT(CURLOPT_HTTP_VERSION,(long)CURL_HTTP_VERSION_1_1);
    OPT(CURLOPT_SSL_VERIFYPEER,1L);
    OPT(CURLOPT_SSL_VERIFYHOST,2L);
    OPT(CURLOPT_CAINFO,CA_BUNDLE);
    OPT(CURLOPT_NOSIGNAL,1L);
    OPT(CURLOPT_CONNECTTIMEOUT,5L);
    OPT(CURLOPT_TIMEOUT,12L);
    OPT(CURLOPT_HTTP_CONTENT_DECODING,0L);
    OPT(CURLOPT_HEADERFUNCTION,headers_cb);
    OPT(CURLOPT_HEADERDATA,r);
    OPT(CURLOPT_WRITEFUNCTION,body_cb);
    OPT(CURLOPT_WRITEDATA,r);
#ifdef RR_FIXTURE_TLS
    /* Only the separately compiled test binary accepts local fixture settings. */
    const char *port=getenv("RR_TEST_PORT"),*ca=getenv("RR_TEST_CA");
    uint64_t p;char route[128];
    if(!decimal(port,65535,&p)||!p||!ca||!*ca)goto done;
    snprintf(route,sizeof(route),"%s:443:127.0.0.1:%s",api?"api.github.com":"release-assets.githubusercontent.com",port);
    connects=curl_slist_append(NULL,route);
    if(!connects)goto done;
    OPT(CURLOPT_CONNECT_TO,connects);OPT(CURLOPT_CAINFO,ca);
#endif
    if(curl_easy_perform(c)!=CURLE_OK||curl_easy_getinfo(c,CURLINFO_RESPONSE_CODE,&code)!=CURLE_OK||code!=r->status||!r->ended)goto done;
    ok=1;
done:
#ifdef RR_FIXTURE_TLS
    curl_slist_free_all(connects);
#endif
    curl_slist_free_all(headers);curl_easy_cleanup(c);return ok;
#undef OPT
#undef HDR
}
int main(int argc,char **argv) {
    uint64_t id=0,limit=MAX_META;
    char url[256];struct response r;
    int asset=0,ok=0;
    if(getuid()==0||geteuid()==0||getgid()==0||getegid()==0)return 2;
    if(argc==2&&!strcmp(argv[1],"--latest"))snprintf(url,sizeof(url),API "/releases/latest");
    else if(argc==4&&!strcmp(argv[1],"--asset")&&decimal(argv[2],9007199254740991ULL,&id)&&id&&decimal(argv[3],MAX_ASSET,&limit)&&limit){
        asset=1;snprintf(url,sizeof(url),API "/releases/assets/%llu",(unsigned long long)id);
    }else return 2;
    /* Independent process-level limit also covers DNS/backend stalls. */
    sigset_t unblocked;
    if(sigemptyset(&unblocked)||sigaddset(&unblocked,SIGALRM)||sigprocmask(SIG_UNBLOCK,&unblocked,NULL)||signal(SIGALRM,SIG_DFL)==SIG_ERR)return 3;
    alarm(27);
    if(curl_global_init(CURL_GLOBAL_DEFAULT)!=CURLE_OK)return 3;
    if(!request(url,1,asset,(size_t)limit,&r))goto out;
    if(r.status==302){
        if(!asset||!r.have_location||!safe_cdn(r.location))goto out;
        char redirect[MAX_URL+1];memcpy(redirect,r.location,strlen(r.location)+1);
        if(!request(redirect,0,asset,(size_t)limit,&r))goto out;
    }
    if(r.status!=200||!r.bytes||(asset&&r.bytes!=limit))goto out;
    if(fflush(stdout)||ferror(stdout))goto out;
    ok=1;
out:
    curl_global_cleanup();alarm(0);
    return ok?0:3;
}
