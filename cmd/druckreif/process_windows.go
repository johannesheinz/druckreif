package main

import (
	"errors"
	"fmt"
	"os/exec"
	"syscall"
	"unsafe"

	"golang.org/x/sys/windows"
)

// runGroup runs a command. When its context ends, the programs that it started end with it.
func runGroup(command *exec.Cmd) error {
	job, err := newJob()
	if err != nil {
		return fmt.Errorf("cannot create a job object: %w", err)
	}
	// Closing the last handle also ends everything that is still running in the job.
	defer windows.CloseHandle(job)
	command.SysProcAttr = &syscall.SysProcAttr{CreationFlags: windows.CREATE_NEW_PROCESS_GROUP}
	command.Cancel = func() error {
		return errors.Join(windows.TerminateJobObject(job, 1), command.Process.Kill())
	}
	if err := command.Start(); err != nil {
		return err
	}
	var assigned error
	err = command.Process.WithHandle(func(handle uintptr) {
		assigned = windows.AssignProcessToJobObject(job, windows.Handle(handle))
	})
	if err = errors.Join(err, assigned); err != nil {
		killed := command.Process.Kill()
		// A program that has already ended cannot be assigned and does not have to be.
		if waited := command.Wait(); killed != nil {
			return waited
		}
		return fmt.Errorf("cannot assign the program to its job object: %w", err)
	}
	return command.Wait()
}

func newJob() (windows.Handle, error) {
	job, err := windows.CreateJobObject(nil, nil)
	if err != nil {
		return 0, err
	}
	var limits windows.JOBOBJECT_EXTENDED_LIMIT_INFORMATION
	limits.BasicLimitInformation.LimitFlags = windows.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
	if _, err := windows.SetInformationJobObject(job, windows.JobObjectExtendedLimitInformation,
		uintptr(unsafe.Pointer(&limits)), uint32(unsafe.Sizeof(limits))); err != nil {
		windows.CloseHandle(job)
		return 0, err
	}
	return job, nil
}

// wasKilled is always false, because Windows does not say why a program ended.
func wasKilled(error) bool { return false }
