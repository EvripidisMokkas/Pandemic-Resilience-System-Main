#!/usr/bin/env python
"""
Test runner for the Pandemic Resilience System.
Executes all unit tests and generates a coverage report.
"""

import os
import sys
import argparse
import subprocess
import datetime


def run_tests(module=None, verbose=False, coverage=False, html_report=False):
    """Run tests with the specified options."""
    command = ['pytest']
    
    if verbose:
        command.append('-v')
        
    if coverage:
        command.extend(['--cov=.', '--cov-report=term'])
        if html_report:
            command.append('--cov-report=html')
            
    if module:
        command.append(module)
    else:
        command.append('tests/')
        
    print(f"Running command: {' '.join(command)}")
    result = subprocess.run(command)
    return result.returncode


def main():
    """Main entry point for the test runner."""
    parser = argparse.ArgumentParser(description='Run PRS tests.')
    parser.add_argument(
        '--module', '-m',
        help='Specific test module to run (e.g., tests/integration/fhir/test_core.py)'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Verbose output'
    )
    parser.add_argument(
        '--coverage', '-c',
        action='store_true',
        help='Run with coverage report'
    )
    parser.add_argument(
        '--html-report', '-html',
        action='store_true',
        help='Generate HTML coverage report'
    )
    
    args = parser.parse_args()
    
    start_time = datetime.datetime.now()
    print(f"Starting tests at {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    return_code = run_tests(
        module=args.module,
        verbose=args.verbose,
        coverage=args.coverage,
        html_report=args.html_report
    )
    
    end_time = datetime.datetime.now()
    duration = end_time - start_time
    print(f"Tests completed at {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total duration: {duration}")
    
    return return_code


if __name__ == '__main__':
    sys.exit(main())
