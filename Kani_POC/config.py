import os
from dotenv import load_dotenv
load_dotenv()

JMETER_PATH = os.getenv("JMETER_PATH")
JMETER_TEST_PLAN = os.getenv("JMETER_TEST_PLAN", "./sample_test.jmx")
