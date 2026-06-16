import * as vscode from 'vscode';
import * as path from 'path';
import * as fs from 'fs';

// Definitions are bundled into the extension under ./defs by `bundle.py`
// (run at `vscode:prepublish`). At runtime we point the sumneko Lua server at
// them via the workspace's Lua.* settings. We DON'T ship our own server.

const LIBRARY_KEY = 'workspace.library';
const PLUGIN_KEY = 'runtime.plugin';
const GLOBALS = ['game', 'instance', 'import', 'getVar', 'setVar', 'removeVar'];

function defsRoot(ctx: vscode.ExtensionContext): string {
    return path.join(ctx.extensionPath, 'defs');
}

/** A workspace looks like a Psych mod project if it contains Lua scripts. */
async function looksLikePsychWorkspace(): Promise<boolean> {
    const hits = await vscode.workspace.findFiles('**/*.lua', '**/node_modules/**', 1);
    return hits.length > 0;
}

async function enableForWorkspace(ctx: vscode.ExtensionContext, silent: boolean) {
    const folders = vscode.workspace.workspaceFolders;
    if (!folders || folders.length === 0) {
        if (!silent) {
            vscode.window.showWarningMessage('Open a folder first to enable Psych LuaProxy defs.');
        }
        return;
    }

    const root = defsRoot(ctx);
    const libPath = path.join(root, 'library');
    const pluginPath = path.join(root, 'plugin.lua');
    if (!fs.existsSync(libPath)) {
        vscode.window.showErrorMessage(
            'Psych LuaProxy: bundled defs missing. Run `python bundle.py` before packaging.'
        );
        return;
    }

    const lua = vscode.workspace.getConfiguration('Lua');

    const libs = new Set<string>(lua.get<string[]>(LIBRARY_KEY) ?? []);
    libs.add(libPath);
    await lua.update(LIBRARY_KEY, [...libs], vscode.ConfigurationTarget.Workspace);

    await lua.update(PLUGIN_KEY, pluginPath, vscode.ConfigurationTarget.Workspace);
    await lua.update('runtime.version', 'LuaJIT', vscode.ConfigurationTarget.Workspace);

    const globals = new Set<string>(lua.get<string[]>('diagnostics.globals') ?? []);
    GLOBALS.forEach((g) => globals.add(g));
    await lua.update('diagnostics.globals', [...globals], vscode.ConfigurationTarget.Workspace);

    if (!silent) {
        vscode.window.showInformationMessage('Psych LuaProxy definitions enabled for this workspace.');
    }
}

export async function activate(ctx: vscode.ExtensionContext) {
    ctx.subscriptions.push(
        vscode.commands.registerCommand('psychLuaProxy.enableForWorkspace', () =>
            enableForWorkspace(ctx, false)
        )
    );

    // Auto-enable once per workspace if it looks like a Psych mod project.
    const flag = 'psychLuaProxy.autoEnabled';
    if (!ctx.workspaceState.get<boolean>(flag) && (await looksLikePsychWorkspace())) {
        await enableForWorkspace(ctx, true);
        await ctx.workspaceState.update(flag, true);
    }
}

export function deactivate() {}
