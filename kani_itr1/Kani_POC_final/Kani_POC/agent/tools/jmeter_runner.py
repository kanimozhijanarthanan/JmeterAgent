import subprocess
from config import JMETER_PATH, JMX_PATH
from agent.tools.file_utils import get_today_jtl_path
import os


def run_jmeter_test() -> str:
    """
    Run JMeter in non-GUI mode using `sample_test.jmx`.
    Output JTL is stored as `results/YYYY-MM-DD.jtl`.
    Returns the JTL path on success, otherwise raises a RuntimeError
    with diagnostics to help the user fix the environment.
    """
    jtl_path = get_today_jtl_path()
    print(f"Running JMeter... writing JTL to {jtl_path}")

    cmd = [
        JMETER_PATH,
        "-n",
        "-t",
        JMX_PATH,
        "-l",
        jtl_path,
    ]

    try:
        # capture output to include in error messages if it fails
        completed = subprocess.run(
            cmd, check=True, capture_output=True, text=True
        )
    except FileNotFoundError as fnf:
        raise RuntimeError(
            f"JMeter executable not found at '{JMETER_PATH}'.\n"
            "Please verify JMETER_PATH in `config.py` points to your jmeter.bat (Windows)\n"
            "or jmeter (Unix) executable."
        ) from fnf
    except subprocess.CalledProcessError as cpe:
        msg = (
            f"JMeter returned non-zero exit code {cpe.returncode}.\n"
            f"Command: {' '.join(cmd)}\n"
        )
        if getattr(cpe, 'stdout', None):
            msg += f"Stdout:\n{cpe.stdout}\n"
        if getattr(cpe, 'stderr', None):
            msg += f"Stderr:\n{cpe.stderr}\n"
        raise RuntimeError(msg) from cpe

    # Verify the JTL file was produced
    if not os.path.exists(jtl_path):
        raise RuntimeError(
            f"JMeter finished but expected JTL not found at '{jtl_path}'."
        )

    print("JMeter test complete.")
    return jtl_path
