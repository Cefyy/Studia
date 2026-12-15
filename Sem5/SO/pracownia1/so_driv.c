/*
 * Systemy operacyjne – pracownia nr 1 „Obsługa sterownika”.
 *
 * Uruchomienie: ./so_driv <ścieżka-do-aplikacji-testowej>
 * Testy lokalne (w maszynie wirtualnej): make test
 *
 * Możesz podzielić rozwiązanie na kilka plików *.c – Makefile skompiluje
 * wszystkie pliki z tego katalogu.
 */
#include <stdio.h>
#include "so-driv-smok.h"
#include <unistd.h>
#include <signal.h>
#include <sys/wait.h>
#include <poll.h>
#include <errno.h>
#include <sys/timerfd.h>
#include <stdint.h>
#include <sys/signalfd.h>
#include <fcntl.h>
#include <string.h>
#include <sys/ioctl.h>

volatile int x_ziovb = 0;

void wykonaj_read(int n, int smok_fd, int pipe_in_fd)
{
  if (n < 1 || n > 2048)
  {
    fprintf(stderr, "read: niepoprawny argument N=%d\n", n);
    return;
  }
  struct smok_change_mode mode;
  mode.new_mode = RAW;
  if (ioctl(smok_fd, SMOK_IOCTL_CHANGE_MODE, &mode) < 0)
  {
    perror("ioctl RAW");
    return;
  }
  char raw_buf[2048];
  size_t total = 0;
  while (total < (size_t)n)
  {
    ssize_t r = read(smok_fd, raw_buf + total, n - total);
    if (r <= 0)
      break;
    total += r;
  }
  if (write(pipe_in_fd, raw_buf, total) < 0)
  {
    perror("write raw_buf");
  }
}
int is_valid_nuc(char c)
{
  if (c == 'A' || c == 'T' || c == 'G' || c == 'C')
    return 1;
  return 0;
}

void wykonaj_block(const char *codon, int n, int smok_fd, int pipe_in_fd)
{
  if (strlen(codon) != 3 || !is_valid_nuc(codon[0]) ||
      !is_valid_nuc(codon[1]) || !is_valid_nuc(codon[2]) || n < 1 || n > 1024)
  {
    fprintf(stderr, "block: niepoprawne argumenty CCC=%s N=%d\n", codon, n);
    return;
  }

  char codon_buf[4] = {codon[0], codon[1], codon[2], '\0'};
  if (write(smok_fd, codon_buf, 4) < 0)
  {
    perror("write codon");
    return;
  }

  struct smok_change_mode mode;
  mode.new_mode = BLOCK;
  if (ioctl(smok_fd, SMOK_IOCTL_CHANGE_MODE, &mode) < 0)
  {
    perror("ioctl BLOCK");
    return;
  }

  char block_buf[2048];
  ssize_t r = read(smok_fd, block_buf, n);
  if (r > 0)
  {
    if (write(pipe_in_fd, block_buf, r) < 0)
    {
      perror("write block_buf");
    }
  }
}
void wykonaj_restart(int smok_fd)
{
  if (ioctl(smok_fd, SMOK_IOCTL_RESTART) < 0)
  {
    perror("ioctl RESTART");
  }
}
void obsluz_polecenie(const char *cmd, int smok_fd, int pipe_in_fd)
{
  int n = 0;
  char codon[4] = {0};
  if (sscanf(cmd, "read %d", &n) == 1)
  {
    wykonaj_read(n, smok_fd, pipe_in_fd);
  }
  else if (sscanf(cmd, "block %3s %d", codon, &n) == 2)
  {
    wykonaj_block(codon, n, smok_fd, pipe_in_fd);
  }
  else if (strcmp(cmd, "restart") == 0)
  {
    wykonaj_restart(smok_fd);
  }
  else
  {
    fprintf(stderr, "Nieznane lub błędne polecenie: %s\n", cmd);
  }
}
int main(int argc, char *argv[])
{
  if (argc != 2)
  {
    fprintf(stderr, "Użycie: %s <ścieżka-do-aplikacji-testowej>\n", argv[0]);
    return 1;
  }

  int pipe_in[2];  // rodzic -> dziecko
  int pipe_out[2]; // dziecko -> rodzic
  int pipe3[2];    // keepalive

  if (pipe(pipe_in) < 0 || pipe(pipe_out) < 0 || pipe(pipe3) < 0)
  {
    perror("pipe");
    return 1;
  }

  pid_t pid = fork();

  if (pid < 0)
  {
    perror("fork");
    _exit(1);
  }
  if (pid == 0)
  {
    dup2(pipe_in[0], 0);
    dup2(pipe_out[1], 1);
    dup2(pipe3[1], 3);

    if (pipe_in[0] > 3)
      close(pipe_in[0]);
    if (pipe_in[1] > 3)
      close(pipe_in[1]);
    if (pipe_out[0] > 3)
      close(pipe_out[0]);
    if (pipe_out[1] > 3)
      close(pipe_out[1]);
    if (pipe3[0] > 3)
      close(pipe3[0]);
    if (pipe3[1] > 3)
      close(pipe3[1]);

    if (signal(SIGUSR1, SIG_IGN) == SIG_ERR)
    {
      perror("signal");
      _exit(1);
    }

    if (signal(SIGUSR2, SIG_IGN) == SIG_ERR)
    {
      perror("signal");
      _exit(1);
    }

    execl(argv[1], argv[1], (char *)NULL);

    perror("execl");
    _exit(1);
  }
  else
  {
    if (close(pipe_in[0]) < 0 ||
        close(pipe_out[1]) < 0 ||
        close(pipe3[1]) < 0)
    {
      perror("close");
      return 1;
    }

    int timer_fd = timerfd_create(CLOCK_MONOTONIC, 0);
    if (timer_fd < 0)
    {
      perror("timerfd_create");
      return 1;
    }

    struct itimerspec timer_spec;
    timer_spec.it_interval.tv_sec = 1;
    timer_spec.it_interval.tv_nsec = 0;
    timer_spec.it_value.tv_sec = 1;
    timer_spec.it_value.tv_nsec = 0;
    if (timerfd_settime(timer_fd, 0, &timer_spec, NULL) < 0)
    {
      perror("timerfd_settime");
      return 1;
    }

    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGUSR2);
    sigprocmask(SIG_BLOCK, &mask, NULL); // Blokujemy SIGUSR2 w procesie
    int sfd = signalfd(-1, &mask, 0);
    if (sfd < 0)
    {
      perror("signalfd");
      return 1;
    }
    int seconds_passed = 0;
    int keep_alive_counter = 0;
    struct pollfd fds[4];
    fds[0].fd = pipe_out[0];
    fds[0].events = POLLIN;
    fds[1].fd = pipe3[0];
    fds[1].events = POLLIN;
    fds[2].fd = timer_fd;
    fds[2].events = POLLIN;
    fds[3].fd = sfd;
    fds[3].events = POLLIN;

    int smok_fd = open("/dev/smok", O_RDWR | O_CLOEXEC);
    char cmd_buf[4096];
    size_t cmd_len = 0;
    while (1)
    {
      int ret = poll(fds, 4, -1);
      if (ret < 0)
      {
        if (errno == EINTR)
        {
          continue;
        }
        perror("poll");
        break;
      }
      if (fds[3].revents & POLLIN)
      {
        struct signalfd_siginfo fdsi;
        if (read(sfd, &fdsi, sizeof(fdsi)) < 0)
        {
          perror("read sfd");
        }
        printf("|%d|%d|\n", seconds_passed, keep_alive_counter);
        fflush(stdout);
      }
      if (fds[2].revents & POLLIN)
      {
        uint64_t expirations;
        if (read(timer_fd, &expirations, sizeof(expirations)) < 0)
        {
          perror("read timer_fd");
        }
        seconds_passed += expirations;
        kill(pid, SIGUSR1);
      }
      if (fds[1].revents & POLLIN)
      {
        char ka_buf[128];
        ssize_t ka_bytes_read = read(pipe3[0], ka_buf, sizeof(ka_buf));
        if (ka_bytes_read > 0)
        {
          for (ssize_t i = 0; i < ka_bytes_read; i++)
          {
            if (ka_buf[i] == '1')
            {
              keep_alive_counter++;
              printf("Otrzymano Keep alive\n");
              fflush(stdout);
            }
          }
        }
      }
      if (fds[1].revents & POLLHUP)
      {
        fds[1].fd = -1;
      }
      if (fds[0].revents & (POLLIN | POLLHUP))
      {
        ssize_t bytes_read = read(pipe_out[0], cmd_buf + cmd_len, sizeof(cmd_buf) - 1 - cmd_len);
        if (bytes_read > 0)
        {
          cmd_len += bytes_read;
          cmd_buf[cmd_len] = '\0';
          char *start = cmd_buf;
          char *nl;
          while ((nl = strchr(start, '\n')) != NULL)
          {
            *nl = '\0';
            obsluz_polecenie(start, smok_fd, pipe_in[1]);
            start = nl + 1;
          }
          size_t remaining = (cmd_buf + cmd_len) - start;
          for (size_t i = 0; i < remaining; i++)
            cmd_buf[i] = start[i];
          cmd_len = remaining;
        }
        else if (bytes_read == 0)
        {
          int status;
          waitpid(pid, &status, 0);
          if (WIFEXITED(status))
          {
            printf("Aplikacja testowa zakończyła działanie: exit %d\n", WEXITSTATUS(status));
          }
          else if (WIFSIGNALED(status))
          {
            printf("Aplikacja testowa zakończyła działanie: signal %d\n", WTERMSIG(status));
          }

          fflush(stdout);
          if (smok_fd >= 0)
            close(smok_fd);
          return 2;
        }
        else
        {
          perror("read");
          break;
        }
      }
    }
  }

  return 0;
}
