// Optional JScript entry for an existing trusted InteractiveHtmlBomForAD project.
// Call only after confirming the board in the active Altium PCB editor.
function ExportQuietIBOM() {
    var stream = null;
    try {
        if (typeof getConfig !== "function" || typeof generateFile !== "function" ||
            typeof generateBom !== "function" || typeof parsePcb !== "function") return;
        if (!PCBServer) return;
        var board = PCBServer.GetCurrentPCBBoard();
        if (!board) return;
        var path = String(board.FileName);
        if (!/^[a-z]:\\.+\.pcbdoc$/i.test(path) || !FileExists(path)) return;
        var dest = path + ".quiet-ibom.html";
        if (FileExists(dest) || !FileExists(CURRENT_PATH + "config.ini")) return;

        var config = getConfig();
        if (!config || !config.PcbOutlineMech1 || !config.htmlConfig) return;
        var result = parsePcb(config);
        if (!result || String(result.board.FileName) !== path) return;
        var data = result.pcbdata;
        if (!data || !data.edges || !data.edges.length) return;
        data.bom = generateBom(result, config, null);
        data.ibom_version = "v2.3";
        config.htmlConfig.settings_version = String(new Date().getTime());

        var payload = LZStr.compressToBase64(JSON.stringify(data));
        var params = JSON.stringify(config.htmlConfig).replace(/</g, "\\u003c");
        var html = generateFile(
            'var pcbdata = JSON.parse(LZString.decompressFromBase64("' + payload + '"))',
            'var config = ' + params
        );
        if (!html || !payload || html.indexOf(payload) < 0) return;

        stream = new ActiveXObject("ADODB.Stream");
        stream.Type = 2;
        stream.Open();
        stream.Charset = "utf-8";
        stream.WriteText(html);
        stream.SaveToFile(dest, 1);  // adSaveCreateNotExist
    } catch (err) {
        // No fallback launch, no retry. A missing artifact means failure.
        return;
    } finally {
        if (stream && stream.State) stream.Close();
    }
}
