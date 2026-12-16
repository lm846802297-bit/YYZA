// 用 DSH 自带的 YAML 解析器（yaml@2.x / js-yaml@4.x）复刻 DSH 的 skill frontmatter 校验规则
// 判据来自 app.asar 加载器原文：目录束 <name>/SKILL.md；name 须 kebab-case；description 必需
// 🔴 2026-10-14 修：原实现把库路径写死成 .dsh/profiles/desktop/node_modules ⇒ 该目录现只剩 js-yaml、
//    已无 yaml 包 ⇒ 脚本一开跑就 MODULE_NOT_FOUND（而 开发进度.md §三百三十五 把它记为「复用」入口
//    ＝ 记载与可运行性脱钩）。⇒ 改为候选路径逐个试 ＋ 裸 require 兜底，并打印实际来源与版本
//    （判据：报「通过」必须附证据源，⛔ 不写死版本号 —— 版本来自运行时实读）。
const fs = require("fs");
const path = require("path");

function loadLib(pkg) {
  const cands = [
    "C:/Users/84680/.dsh/profiles/desktop/node_modules/" + pkg,
    "C:/Users/84680/AppData/Local/Programs/DSH Desktop/resources/app/node_modules/" + pkg,
    // 🔴 2026-12-16：DSH 升级（DSH NEXT）后 .dsh/profiles/desktop/node_modules 里 js-yaml 被清掉
    //    （yaml 仍在、全 .dsh 搜不到 js-yaml）⇒ 门禁误红。补本机现存的 js-yaml@4.1.1 候选
    //    （Trae CN 自带，同 4.x 系），并保留裸 require 兜底。
    "C:/Users/84680/AppData/Local/Programs/Trae CN/resources/app/node_modules/" + pkg,
    pkg,
  ];
  const errs = [];
  for (const c of cands) {
    try {
      return { mod: require(c), from: c };
    } catch (e) {
      errs.push(`  ${c} (${e.code || e.message})`);
    }
  }
  console.error(`无法加载 ${pkg}，已试过：\n${errs.join("\n")}`);
  // 🔴 2026-10-28：改 2 → 3。本器现在由 `tools/check_skill_bundle.py` 外壳登记进门禁，
  //    外壳按「0 通过 / 1 有违规 / 3 环境不满足」映射（判据 35st：缺依赖 ≠ 违规）。
  //    本仓 `rc=2` 的既有语义是「没查到／仅提示」，⛔ 别让「缺 yaml 库」混进去。
  process.exit(3);
}
const _y = loadLib("yaml");
const _j = loadLib("js-yaml");
const YAML = _y.mod;
const jsYaml = _j.mod;
const libVer = (p) => {
  try {
    return require(p + "/package.json").version;
  } catch {
    return "?";
  }
};

// 🔴 2026-10-28：BASE 可被环境变量覆盖，用于阳性对照（⛔ 不靠真实目录自证器有效）
const BASE =
  process.env.DSH_SKILLS_BASE || "C:/Users/84680/Desktop/有翼之暗开发项目（副本）/.dsh/skills";
const KEBAB = /^[a-z0-9]+(-[a-z0-9]+)*$/;

const dirs = fs
  .readdirSync(BASE, { withFileTypes: true })
  .filter((d) => d.isDirectory())
  .map((d) => d.name)
  .sort();

let bad = [];
// 🔴 2026-10-28：退役残渣单列 —— 不判红、但也⛔ 不静默通过（本项目铁律：打了勾不等于器有效）
const retired = [];
console.log(`目录数: ${dirs.length}`);
console.log(`解析器: yaml@${libVer(_y.from)} ← ${_y.from}`);
console.log(`        js-yaml@${libVer(_j.from)} ← ${_j.from}\n`);

for (const name of dirs) {
  const md = path.join(BASE, name, "SKILL.md");
  if (!fs.existsSync(md)) {
    // 🔴 2026-10-28 修误报：已退役的 skill 目录只剩本地态（.trash／.bak_x 等 . 开头项），
    //    SKILL.md 已被退役流程移除 ⇒ 这是「退役残渣」而非红线；但必须单列打印，⛔ 不许静默放过。
    const entries = fs.readdirSync(path.join(BASE, name));
    const nonDot = entries.filter((e) => !e.startsWith("."));
    if (!nonDot.length) {
      retired.push(name);
      console.log(
        `[-- ] ${name.padEnd(30)} 退役残渣（仅剩 ${entries.join("、") || "（空目录）"} 等本地态，跳过）`
      );
      continue;
    }
    // 目录里有非 dot 内容（脚本/文档）却没有 SKILL.md ⇒ 仍判红，但文案要能分诊
    bad.push([name, "缺 SKILL.md（但目录内有内容 ⇒ 可能是退役没清干净，须人工确认）"]);
    continue;
  }
  const txt = fs.readFileSync(md, "utf8");
  const m = txt.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) {
    bad.push([name, "无闭合 frontmatter"]);
    continue;
  }
  let obj;
  try {
    obj = YAML.parse(m[1]);
  } catch (e) {
    bad.push([name, `yaml 解析失败: ${e.message}`]);
    continue;
  }
  // 交叉用 js-yaml 再解一次，两解析器一致才认
  let obj2;
  try {
    obj2 = jsYaml.load(m[1]);
  } catch (e) {
    bad.push([name, `js-yaml 解析失败: ${e.message}`]);
    continue;
  }
  const issues = [];
  if (obj.name !== name) issues.push(`name=${JSON.stringify(obj.name)} != 目录名`);
  if (!KEBAB.test(String(obj.name))) issues.push(`name 非 kebab-case`);
  if (!obj.description || !String(obj.description).trim()) issues.push("description 空/缺失");
  const dLen = obj.description ? String(obj.description).trim().length : 0;
  const agree = obj.name === obj2.name && String(obj.description) === String(obj2.description);
  if (!agree) issues.push("yaml 与 js-yaml 解析结果不一致");

  console.log(
    `[${issues.length ? "!! " : "OK "}] ${name.padEnd(30)} desc=${String(dLen).padStart(4)}字  keys=${Object.keys(obj).length}` +
      (issues.length ? "  ← " + issues.join("；") : "")
  );
  if (issues.length) bad.push([name, issues.join("；")]);
}

// 🔴 2026-10-28 Lead 定口径：分母只算「真校验过的目录」——跳过的退役残渣⛔ 不进分子也不进分母，
//    否则「12/12 通过」会被误读成 12 个都验过（实际只验了 11 个）。跳过项必须显式列出。
const checked = dirs.length - retired.length;
const skippedNote = retired.length
  ? `（另跳过 ${retired.length} 个退役残渣，未校验 SKILL.md）`
  : "";
console.log(
  `\n=== 结果: ${checked - bad.length}/${checked} 通过${skippedNote}（DSH 加载器规则复刻）===`
);
if (retired.length) {
  // 跳过项不计入不通过，但⛔ 不许静默 —— 名单 + 校验口径都必须露出，防「全绿」掩盖真问题
  console.log(`跳过（退役残渣）: ${retired.length} 个 -> ${retired.join("、")}`);
  console.log(
    `校验口径: 目录 ${dirs.length} 个 = 实际校验 ${checked} 个` +
      `（通过 ${checked - bad.length} / 不通过 ${bad.length}）＋ 跳过 ${retired.length} 个（未校验）`
  );
}
if (bad.length) {
  console.log("不通过：");
  bad.forEach((b) => console.log("  !!", b[0], "->", b[1]));
  process.exit(1);
}
console.log("全部满足：目录束结构 / kebab-case name / description 非空 / 双解析器一致");
if (retired.length)
  console.log(`注意：上面「全部满足」不含那 ${retired.length} 个退役残渣（未校验 SKILL.md，见上）`);
