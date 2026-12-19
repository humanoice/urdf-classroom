// Keep the original student files intact. Prepare smaller HTTPS responses for Modal.
import fs from "node:fs";
import { brotliCompressSync, constants } from "node:zlib";

fs.mkdirSync(".cache/br", { recursive: true });
function compress(input, name) {
  const output = ".cache/br/" + name + ".br";
  const source = fs.readFileSync(input);
  fs.writeFileSync(
    output,
    brotliCompressSync(source, {
      params: { [constants.BROTLI_PARAM_QUALITY]: 6 },
    }),
  );
}
compress("web/dist/lab.js", "lab.js");
for (const name of fs.readdirSync("model/meshes")) {
  if (name.endsWith(".STL")) compress("model/meshes/" + name, name);
}

const lock = JSON.parse(fs.readFileSync("package-lock.json"));
const notices = [];
for (const [directory, pkg] of Object.entries(lock.packages)) {
  if (!directory || pkg.dev) continue;
  const name = directory.replace("node_modules/", "");
  const notice =
    name === "urdf-loader"
      ? fs
          .readFileSync(directory + "/README.md", "utf8")
          .split("# LICENSE")
          .at(-1) +
        "\n" +
        fs.readFileSync("cloud/Apache-2.0.txt", "utf8")
      : fs.readFileSync(directory + "/LICENSE", "utf8");
  notices.push(name + " " + pkg.version + "\n" + notice);
}
fs.appendFileSync("web/dist/lab.js.LEGAL.txt", "\n" + notices.join("\n"));
