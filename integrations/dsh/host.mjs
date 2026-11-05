/** Non-generative interoperability driver using the actual DSH plugin host and native executor. */
import { runProfile } from "@deepseek-ai/dsh/profile-boot";
import { loadLayeredEnv } from "@deepseek-ai/dsh-app-boot";
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { createInterface } from "node:readline";
import { randomUUID } from "node:crypto";

if (!process.env.MCP_TOKEN) throw new Error("Missing scoped MCP_TOKEN");
const directory = fileURLToPath(new URL(".", import.meta.url));
process.env.DSH_HOME = path.join(process.env.AFTERCARE_ROOT || path.resolve(directory,"../.."), ".runtime/dsh-home");
const profile = path.join(process.env.DSH_HOME, "profiles", "aftercare");
mkdirSync(profile, { recursive: true });
writeFileSync(
  path.join(profile, "package.json"),
  JSON.stringify({
    name: "aftercare-local-profile",
    private: true,
    dsh: { profile: { bundles: [] } },
  }),
);
const { ctx } = await runProfile({
  profile: "aftercare",
  environment: loadLayeredEnv("dsh"),
  patchFiles: [path.join(directory, "plugin.yaml")],
  args: [],
});
try {
  const names = ctx.tools.schemas().map((t) => t.name);
  if (!names.includes("mcp__aftercare__get_order"))
    throw new Error("DSH did not discover order tool");
  console.log("AFTERCARE " + JSON.stringify({ names }));
  for await (const line of createInterface({ input: process.stdin })) {
    const { tool, args } = JSON.parse(line);
    const result = await ctx.tools.execute({
      callId: randomUUID(),
      name: "mcp__aftercare__" + tool,
      arguments: args,
      signal: AbortSignal.timeout(30000),
    });
    console.log("AFTERCARE " + JSON.stringify(result));
  }
} finally {
  await ctx.fiber.dispose();
}
