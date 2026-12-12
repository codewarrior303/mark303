export function convertToMarkdown(filePath: string): Promise<string>;
export function convertFile(filePath: string, outputPath?: string): Promise<string>;

declare const _default: {
  convertToMarkdown: typeof convertToMarkdown;
  convertFile: typeof convertFile;
};
export default _default;
