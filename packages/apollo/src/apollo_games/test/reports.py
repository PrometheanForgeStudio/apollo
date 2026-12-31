"""Reports of test results: JUnit XML for CI, HTML for people."""

from datetime import datetime
from pathlib import Path
from typing import Dict, List
from xml.sax.saxutils import escape, quoteattr

from apollo_games.test.models import TestConfig, TestResult, TestStatus, TestType


def write_junit_xml(config: TestConfig, results: List[TestResult]) -> Path:
    """Generate JUnit XML report for CI."""
    out_path = config.output_dir / "reports" / f"junit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"

    xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    xml_lines.append(f'<testsuites name="Apollo" timestamp="{datetime.now().isoformat()}">')

    # Group by test type
    by_type: Dict[TestType, List[TestResult]] = {}
    for result in results:
        by_type.setdefault(result.test_case.test_type, []).append(result)

    for test_type, type_results in by_type.items():
        xml_lines.append(f'  <testsuite name="{test_type.value}" tests="{len(type_results)}">')
        for result in type_results:
            xml_lines.append(f'    <testcase name={quoteattr(result.test_case.name)} classname={quoteattr(result.test_case.file_path)} time="{result.duration_ms/1000:.3f}">')
            if result.status == TestStatus.FAILED:
                xml_lines.append(f'      <failure message="Test failed">{escape(result.error)}</failure>')
            elif result.status == TestStatus.ERROR:
                xml_lines.append(f'      <error message="Test error">{escape(result.error)}</error>')
            elif result.status == TestStatus.TIMEOUT:
                xml_lines.append(f'      <failure message="Timeout">Test timed out after {result.test_case.timeout_seconds}s</failure>')
            elif result.status == TestStatus.SKIPPED:
                xml_lines.append(f'      <skipped/>')
            xml_lines.append('    </testcase>')
        xml_lines.append('  </testsuite>')

    xml_lines.append('</testsuites>')
    out_path.write_text("\n".join(xml_lines))

    return out_path


def write_html(config: TestConfig, results: List[TestResult]) -> Path:
    """Generate HTML test report."""
    out_path = config.output_dir / "reports" / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"

    passed = sum(1 for r in results if r.status == TestStatus.PASSED)
    failed = sum(1 for r in results if r.status == TestStatus.FAILED)
    errors = sum(1 for r in results if r.status == TestStatus.ERROR)
    skipped = sum(1 for r in results if r.status == TestStatus.SKIPPED)
    total = len(results)

    html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Apollo - Test Report</title>
    <style>
        body {{ font-family: system-ui; margin: 2rem; }}
        .summary {{ display: flex; gap: 1rem; margin-bottom: 2rem; }}
        .card {{ padding: 1rem; border-radius: 8px; color: white; min-width: 120px; }}
        .passed {{ background: #27ae60; }}
        .failed {{ background: #c0392b; }}
        .error {{ background: #e74c3c; }}
        .skipped {{ background: #f39c12; }}
        .total {{ background: #2c3e50; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ padding: 0.5rem; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background: #f8f9fa; }}
        .status-passed {{ color: #27ae60; }}
        .status-failed {{ color: #c0392b; }}
        .status-error {{ color: #e74c3c; }}
        .status-skipped {{ color: #f39c12; }}
    </style>
</head>
<body>
    <h1>Apollo - Test Report</h1>
    <p>Generated: {datetime.now().isoformat()}</p>

    <div class="summary">
        <div class="card total">Total: {total}</div>
        <div class="card passed">Passed: {passed}</div>
        <div class="card failed">Failed: {failed}</div>
        <div class="card error">Errors: {errors}</div>
        <div class="card skipped">Skipped: {skipped}</div>
    </div>

    <h2>Test Results</h2>
    <table>
        <thead>
            <tr><th>Test</th><th>Type</th><th>Status</th><th>Duration (ms)</th><th>Output</th></tr>
        </thead>
        <tbody>
"""

    for result in results:
        status_class = f"status-{result.status.value.lower()}"
        output_preview = (result.output[:200] + "...") if len(result.output) > 200 else result.output
        output_preview = output_preview.replace("<", "&lt;").replace(">", "&gt;")
        html += f"""
            <tr>
                <td>{result.test_case.name}</td>
                <td>{result.test_case.test_type.value}</td>
                <td class="{status_class}">{result.status.value.upper()}</td>
                <td>{result.duration_ms:.1f}</td>
                <td><pre>{output_preview}</pre></td>
            </tr>"""

    html += """
        </tbody>
    </table>
</body>
</html>"""

    out_path.write_text(html)
    return out_path
