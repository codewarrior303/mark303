import { execFile, spawnSync } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

function findPython() {
  for (const cmd of ["python3", "python"]) {
    const res = spawnSync(cmd, ["--version"], { stdio: "ignore" });
    if (res.status === 0) return cmd;
  }
  throw new Error("Python 3.10+ is required for mark303.");
}

function ensureMark303(pythonCmd) {
  const check = spawnSync(pythonCmd, ["-c", "import mark303"], { stdio: "ignore" });
  if (check.status === 0) return;
  const install = spawnSync(pythonCmd, ["-m", "pip", "install", "mark303"], {
    stdio: "inherit",
  });
  if (install.status !== 0) {
    throw new Error("Failed to install Python package 'mark303'. Run: pip install mark303");
  }
}

/**
 * Convert a document (PDF, DOCX, PPTX, XLSX, HTML, CSV, JSON, XML, TXT) to Markdown.
 * @param {string} filePath - Path to the input file.
 * @returns {Promise<string>} The converted Markdown content.
 */
export async function convertToMarkdown(filePath) {
  const pythonCmd = findPython();
  ensureMark303(pythonCmd);
  const script = [
    "import sys",
    "from mark303 import Mark303",
    "print(Mark303().convert(sys.argv[1]).text_content)",
  ].join("; ");
  const { stdout } = await execFileAsync(pythonCmd, ["-c", script, filePath], {
    maxBuffer: 50 * 1024 * 1024,
  });
  return stdout.trimEnd();
}

/**
 * Convert a document to Markdown and optionally save it to an output file.
 * @param {string} filePath - Path to the input file.
 * @param {string} [outputPath] - Optional path to write the Markdown file.
 * @returns {Promise<string>} The converted Markdown content.
 */
export async function convertFile(filePath, outputPath) {
  const markdown = await convertToMarkdown(filePath);
  if (outputPath) {
    await writeFile(outputPath, markdown, "utf8");
  }
  return markdown;
}

export default { convertToMarkdown, convertFile };
