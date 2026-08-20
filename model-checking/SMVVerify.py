import subprocess
import time
import os

def run_smv(file_path, nuxmv_dir):
    """Runs an SMV file with nuXmv, using the 'time' command to measure execution time."""

    original_dir = os.getcwd()
    try:
        # Construct the shell command with time. We drive nuXmv with a command
        # script (-source) so CTL specifications are checked with the BDD engine and
        # the safety invariant (INVARSPEC) with IC3. `file_path` is that script.
        command = f"time ./nuXmv -source '{file_path}'"  # Quote to handle spaces

        # Change to the nuXmv directory (restored in `finally`, even on error, so a
        # failed run does not leave the process in the wrong working directory).
        os.chdir(nuxmv_dir)

        # Run the command and capture output including timing information
        process = subprocess.run(command, shell=True, capture_output=True, text=True, check=True)
        output = process.stderr  # time command outputs to stderr

        # Extract execution time from output (this is system-dependent; adjust as needed)
        lines = output.splitlines()
        time_line = [line for line in lines if line.startswith("real")]
        if time_line:
            execution_time_str = time_line[0].split()[1]  # Extract the time value
            # Convert time format (e.g., "0m0.123s") to seconds
            m, s = execution_time_str.split('m')
            execution_time = float(m) * 60 + float(s[:-1])
        else:
            execution_time = None  # handle case where time info isn't found

        return process.stdout, execution_time

    except subprocess.CalledProcessError as e:
        print(f"Error running nuXmv: {e}")
        return e.stdout, None
    except FileNotFoundError:
        print(f"Error: nuXmv executable not found at {nuxmv_dir}")
        return None, None
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return None, None
    finally:
        os.chdir(original_dir)


def run_smv_file():
    start = time.time()
    nuxmv_dir = '/Users/yiyang/Downloads/nuXmv-2.1.0-macos-universal/bin'
    # project_dir is this file's directory, so the files are found regardless of cwd.
    project_dir = os.path.dirname(os.path.abspath(__file__))
    cmd_path = os.path.join(project_dir, 'nuxmv_commands.cmd')  # written by Interface_NuSMV
    print(f"Running {os.path.join(project_dir, 'test1.smv')}")
    output, exec_time = run_smv(cmd_path, nuxmv_dir)
    #print("Time:", str(time))
    print("Output:", str(output))
    end= time.time()
    if exec_time is not None:
        print(f"Execution time for CTL model checking: {end-start:.3f} seconds\n")
    else:
        print("Could not extract execution time from nuXmv output.\n")

#run_smv_file()

