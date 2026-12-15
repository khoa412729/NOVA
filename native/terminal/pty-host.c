/* PTY host for DroidPilot's existing authenticated terminal transport.
 * Input frames: D + BE32 length + bytes; W + BE32(4) + BE16 rows/cols; E + BE32(0).
 * The PTY byte stream is forwarded unchanged on stdout. */
#include <pty.h>
#include <unistd.h>
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <stdio.h>

static volatile sig_atomic_t stopped;
static void stop(int sig) { stopped = sig; }
static int read_exact(int fd, void *ptr, size_t n) {
    unsigned char *p=ptr;
    while(n) {
        ssize_t k=read(fd,p,n);
        if(k<0 && errno==EINTR && !stopped) continue;
        if(k<=0) return -1;
        p+=k; n-=(size_t)k;
    }
    return 0;
}
static int write_all(int fd, const void *ptr, size_t n) {
    const unsigned char *p=ptr;
    while(n) {
        ssize_t k=write(fd,p,n);
        if(k<0 && errno==EINTR && !stopped) continue;
        if(k<=0) return -1;
        p+=k; n-=(size_t)k;
    }
    return 0;
}
static void eof_to_pty(int master) {
    struct termios t;
    unsigned char c=4;
    if(tcgetattr(master,&t)==0 && t.c_cc[VEOF]!=(cc_t)_POSIX_VDISABLE)c=t.c_cc[VEOF];
    (void)write_all(master,&c,1);
}
int main(int argc,char **argv) {
    if(argc<4)return 2;
    struct winsize w={.ws_row=(unsigned short)atoi(argv[1]),.ws_col=(unsigned short)atoi(argv[2])};
    int master=-1,status=0,input_open=1;
    pid_t child=forkpty(&master,NULL,NULL,&w);
    if(child<0){perror("forkpty");return 1;}
    if(child==0){
        setenv("TERM","xterm-256color",0);
        execvp(argv[3],argv+3);
        perror("exec");_exit(127);
    }
    struct sigaction sa={0};sa.sa_handler=stop;sigemptyset(&sa.sa_mask);
    sigaction(SIGTERM,&sa,NULL);sigaction(SIGINT,&sa,NULL);sigaction(SIGHUP,&sa,NULL);
    signal(SIGPIPE,SIG_IGN);
    unsigned char buf[16384];
    while(!stopped) {
        struct pollfd p[2]={{master,POLLIN|POLLHUP,0},{input_open?STDIN_FILENO:-1,POLLIN|POLLHUP,0}};
        int rc=poll(p,2,-1);
        if(rc<0){if(errno==EINTR)continue;break;}
        if(p[0].revents&(POLLIN|POLLHUP|POLLERR)){
            ssize_t n=read(master,buf,sizeof buf);
            if(n<=0){if(n<0 && errno==EINTR)continue;break;}
            if(write_all(STDOUT_FILENO,buf,(size_t)n)<0)break;
        }
        if(input_open && p[1].revents&(POLLIN|POLLHUP|POLLERR)){
            unsigned char h[5];
            if(read_exact(STDIN_FILENO,h,5)<0){input_open=0;eof_to_pty(master);continue;}
            uint32_t len=((uint32_t)h[1]<<24)|((uint32_t)h[2]<<16)|((uint32_t)h[3]<<8)|h[4];
            if(h[0]=='D'){
                while(len&&!stopped){size_t n=len>sizeof buf?sizeof buf:len;if(read_exact(0,buf,n)<0||write_all(master,buf,n)<0){stopped=1;break;}len-=(uint32_t)n;}
            }else if(h[0]=='W'&&len==4){
                if(read_exact(0,buf,4)<0)break;
                w.ws_row=(unsigned short)((buf[0]<<8)|buf[1]);w.ws_col=(unsigned short)((buf[2]<<8)|buf[3]);
                (void)ioctl(master,TIOCSWINSZ,&w);
            }else if(h[0]=='E'&&len==0){eof_to_pty(master);}
            else break;
        }
    }
    close(master);
    if(stopped)kill(-child,SIGHUP);
    while(waitpid(child,&status,0)<0){if(errno!=EINTR)return 1;}
    if(WIFEXITED(status))return WEXITSTATUS(status);
    return WIFSIGNALED(status)?128+WTERMSIG(status):1;
}
