# Engines and their bridges

## Choosing

Three questions decide it: where must it run, how must it look, and who builds it (can the agent read the engine's files).

| Engine | Pick when | Cost to the agent |
|---|---|---|
| **Single-page HTML + three.js** (default) | Web game or demo; players open a link | None: everything is text the agent reads and edits |
| Unity | Mobile, VR/XR, console, cross-platform | Scene work happens in the editor; needs the Unity MCP bridge |
| Godot | Small 2D/3D, free and open | Text scene files; consoles only through porting partners |
| Unreal | High-end 3D on PC/console | Binary assets the agent cannot read; no web export |

When the user has no engine in mind, recommend single-page HTML + three.js: one `index.html` loading three.js from a CDN as an ES module, no build step, tested in the browser. Grow it to a Vite or Next.js project only when the game outgrows one file. `threejs-builder`, when installed, scaffolds it.

Record the choice in the GDD's tech section and in `TECH-STACK.md` (`core-polygon-project-standard`, when installed, provides the studio template).

## Unity: AnkleBreaker Unity MCP

**Check first:** the session has `mcp__unity__*` tools, or `claude mcp list` shows `unity … ✔ Connected`. If connected, stop here: `unity-mcp-skill`, when installed, covers using it.

Setup, walking the user through each step and confirming it before the next:

1. Unity Hub with **Unity 2022.3 LTS** (Archive tab) and the **WebGL Build Support** module; a project from the **3D URP** template ("Universal 3D" in newer Hubs). Personal licence is enough. Node.js 18+ and Git are needed too.
2. In Unity: Window › Package Manager › + › *Add package from git URL*:
   ```
   https://github.com/AnkleBreaker-Studio/unity-mcp-plugin.git#main
   ```
   Confirm Window › AB Unity MCP › Dashboard shows the bridge running on port 7890.
3. Server (you may run these for the user):
   ```
   mkdir -p ~/tools && cd ~/tools
   git clone --branch main https://github.com/AnkleBreaker-Studio/unity-mcp-server.git
   cd unity-mcp-server && npm ci
   claude mcp add unity -s user -- node ~/tools/unity-mcp-server/src/index.js
   ```
4. The user restarts Claude Code with Unity open, then `claude mcp list` should show `unity` connected. `failed` almost always means Unity is closed.

On first use, call `unity_list_instances`; with more than one editor open, ask which project and `unity_select_instance` it.

## Blender MCP (3D pre-production)

**Check first:** the session has `mcp__blender__*` tools, or `claude mcp list` shows `blender` connected.

Setup: Blender 4.2+, opened once and closed. Then macOS `curl -LsSf https://www.mcp-for-blender.com/install.sh | sh` (Windows: `irm https://www.mcp-for-blender.com/install.ps1 | iex`). In Blender press N, open the **MCP for Blender** tab, click **Connect**, keep Blender open, restart Claude Code.
