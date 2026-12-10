/* Bounded cgroup v2 events classifier; no path access, signals or control.
 * Input must be a captured kernel cgroup.events file from a separately verified
 * cgroup. Unknown fields fail closed until explicitly reviewed.
 */
#include <stdio.h>
#include <string.h>
static int classify_events(char *b,size_t n){
    if(n==0||n>=257||b[n-1]!='\n'||memchr(b,0,n))return 3;
    int populated=-1,frozen=-1;
    size_t i=0;
    while(i<n){
        char *end=memchr(b+i,'\n',n-i);
        if(!end)return 3;
        size_t len=(size_t)(end-(b+i));
        if(len==11&&!memcmp(b+i,"populated ",10)&&(b[i+10]=='0'||b[i+10]=='1')){
            if(populated!=-1)return 3;
            populated=b[i+10]-'0';
        }else if(len==8&&!memcmp(b+i,"frozen ",7)&&(b[i+7]=='0'||b[i+7]=='1')){
            if(frozen!=-1)return 3;
            frozen=b[i+7]-'0';
        }else return 3;
        i+=len+1;
    }
    if(populated<0||frozen<0)return 3;
    return populated||frozen?6:0;
}

#ifndef RR_CGROUP_EVENTS_LIBRARY
int main(int argc,char **argv){
    (void)argv;
    if(argc!=1)return 2;
    char b[257];
    size_t n=fread(b,1,sizeof(b),stdin);
    if(ferror(stdin))return 3;
    int rc=classify_events(b,n);
    if(rc==0)puts("observed_empty");
    else if(rc==6)puts("not_quiescent");
    return rc;
}
#endif
