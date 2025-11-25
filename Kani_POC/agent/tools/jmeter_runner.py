import os
import subprocess
from datetime import datetime

def run_jmeter_test():
    """Runs JMeter in non-GUI mode and returns the output JTL file path."""
    today = datetime.now().strftime("%Y-%m-%d")
    results_dir = "./results"
    os.makedirs(results_dir, exist_ok=True)

    jtl_path = f"{results_dir}/{today}.jtl"

    jmeter_path = os.getenv("JMETER_PATH")
    test_plan = os.getenv("JMETER_TEST_PLAN", "./sample_test.jmx")

    cmd = [
        jmeter_path,
        "-n",
        "-t", test_plan,
        "-l", jtl_path
    ]

    print("Running JMeter test...")

    subprocess.run(cmd, check=True)

    print("JMeter test complete.")
    return jtl_path
