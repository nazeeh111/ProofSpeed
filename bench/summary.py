"""Summarize completed and partial measurements in the job log."""
from pathlib import Path
import sys

from grh import summary

if __name__ == "__main__":
    summary(Path(sys.argv[1]))
