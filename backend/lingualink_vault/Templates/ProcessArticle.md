<%*
const filePath = tp.file.path(true);                // 相对路径
const vaultPath = app.vault.adapter.getBasePath();   // Vault 绝对路径
const fullPath = vaultPath + "\\" + filePath;        // 完整文件路径

// 构造命令（双引号防空格）
const cmd = `"D:\\Dev\\LinguaLink\\backend\\venv\\Scripts\\python.exe" "D:\\Dev\\LinguaLink\\backend\\trigger.py" "${fullPath}"`;

try {
    // 调用 Templater 的系统命令接口
    const result = await tp.system.run_command(cmd);
    console.log(result);
    new Notice("✅ 处理完成！");
} catch (e) {
    console.error(e);
    new Notice("❌ 处理失败：" + e.message);
}
%>