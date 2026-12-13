// Builds report/slides/osgd_talk.pptx (16:9) for the 5-minute video.
//   cd report/slides && NODE_PATH=<dir with node_modules/pptxgenjs> node build_deck.js
// Narration for every slide is in the speaker notes.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const ROOT = path.resolve(__dirname, "../..");          // project folder
const A = (f) => path.join(__dirname, "assets", f);
const R = (f) => path.join(ROOT, "results", f);
const b64 = (p) => "data:image/png;base64," + fs.readFileSync(p).toString("base64");

const THEME = {
  name: "OSGD dark",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "000000", lt1: "FFFFFF", dk2: "1A1A1A", lt2: "A6A6A6",
    accent1: "F28C28",   // learned patterns
    accent2: "5BA4E6",   // Gray code
    accent3: "7F7F7F",   // random
    accent4: "4D4D4D",   // other baselines
    accent5: "262626",   // card fill
    accent6: "D9D9D9",
    hlink: "F28C28", folHlink: "F2B880",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";              // 10 x 5.625 in
pres.title = "Auto-Tuning Structured Light with Optical SGD";
pres.author = "Chung-Ting Tsai";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

const FOOTER = "Auto-tuning structured light  ·  15-463 final project  ·  Chung-Ting Tsai";

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.45, w: 8.8, h: 0.95,
        fontSize: 32, bold: true, color: C.background1, align: "left", valign: "bottom", margin: 0 },
      text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 1.42, w: 8.8, h: 0.8,
        fontSize: 18, color: C.background2, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.dk1 },
  margin: [0.4, 0.5, 0.45, 0.5],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.65,
        fontSize: 30, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 },
      text: "" } },
    { text: { text: FOOTER, options: { x: 0.85, y: 5.25, w: 6.0, h: 0.25, fontSize: 9, color: C.background2,
        margin: 0, isTextBox: true } } },
  ],
  slideNumber: { x: 0.5, y: 5.3, w: 0.3, h: 0.25, fontSize: 9, color: HEX.lt2, fontFace: "Calibri", margin: 0, valign: "top" },
});
pres.defineSlideMaster({
  title: "PHOTO_RIGHT",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.65,
        fontSize: 30, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 },
      text: "" } },
    { placeholder: { options: { name: "rigphoto", type: "pic", x: 0.5, y: 1.1, w: 5.4, h: 3.75,
        color: C.background2 }, text: "Insert a photo of the rig" } },
    { text: { text: FOOTER, options: { x: 0.85, y: 5.25, w: 6.0, h: 0.25, fontSize: 9, color: C.background2,
        margin: 0, isTextBox: true } } },
  ],
  slideNumber: { x: 0.5, y: 5.3, w: 0.3, h: 0.25, fontSize: 9, color: HEX.lt2, fontFace: "Calibri", margin: 0, valign: "top" },
});

// ---------- helpers ----------
const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, color: C.background1,
  fontSize: 16, valign: "top" }, o));
const card = (s, x, y, w, h, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE,
  { x, y, w, h, rectRadius: 0.08, fill: { color: C.accent5 }, line: { color: C.accent5 }, objectName: name });
const bullets = (s, items, o) => s.addText(items.map((t, i) => ({ text: t,
  options: { bullet: { indent: 14 }, breakLine: i < items.length - 1, paraSpaceAfter: 8 } })),
  Object.assign({ isTextBox: true, margin: 0, color: C.background1, fontSize: 16, valign: "top" }, o));

// =====================================================================
// 1. Title
pres.addSection({ title: "Intro" });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Intro" });
s.addText("Auto-Tuning Structured Light with Optical SGD", { placeholder: "title" });
s.addText([
  { text: "on a consumer projector and a DSLR", options: { breakLine: true } },
  { text: "Chung-Ting Tsai  ·  15-463/663/862 Computational Photography  ·  Final project",
    options: { fontSize: 13 } },
], { placeholder: "body" });
s.addImage({ path: R("scene2_cups/3d_exp2_iso400_avg2_best_still.png"), x: 2.3, y: 2.2, w: 5.4, h: 3.04,
  objectName: "3D still of the mugs" });
T(s, "Re-implementation of Chen, Mirdehghan, Fidler & Kutulakos, CVPR 2020", { x: 0.6, y: 5.25, w: 6.5, h: 0.25,
  fontSize: 10, color: C.background2 });
s.addNotes("Hi, I'm Chung-Ting. For my final project I re-implemented a CVPR 2020 paper that learns structured-light " +
  "patterns directly on real hardware, and I tested it with a cheap projector and a DSLR camera. " +
  "What you see here is a 3D scan made with only four of the learned patterns.");

// 2. Problem
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Intro" });
s.addText("Which patterns should we project?", { placeholder: "title" });
// diagram: projector -> scene <- camera
card(s, 0.5, 1.25, 1.35, 0.7, "projector box");
T(s, "Projector", { x: 0.5, y: 1.25, w: 1.35, h: 0.7, align: "center", valign: "middle", fontSize: 14, bold: true });
card(s, 0.5, 3.0, 1.35, 0.7, "camera box");
T(s, "Camera", { x: 0.5, y: 3.0, w: 1.35, h: 0.7, align: "center", valign: "middle", fontSize: 14, bold: true });
s.addShape(pres.shapes.OVAL, { x: 3.0, y: 2.0, w: 1.1, h: 1.1, fill: { color: C.accent4 }, line: { color: C.accent4 },
  objectName: "scene" });
T(s, "scene", { x: 3.0, y: 2.0, w: 1.1, h: 1.1, align: "center", valign: "middle", fontSize: 13 });
s.addShape(pres.shapes.LINE, { x: 1.85, y: 1.6, w: 1.25, h: 0.75, line: { color: C.accent1, width: 2, endArrowType: "triangle" } });
s.addShape(pres.shapes.LINE, { x: 1.85, y: 2.8, w: 1.25, h: 0.55, flipV: true, line: { color: C.background2, width: 2, beginArrowType: "triangle" } });
bullets(s, [
  "For every camera pixel: which projector column lit it?",
  "Then depth follows by triangulation, like stereo",
  "Classic codes need many images (10 to 40)",
], { x: 0.5, y: 3.95, w: 4.3, h: 1.0, fontSize: 15 });
// pattern strips
const strip = (y, label, img, h) => {
  T(s, label, { x: 5.2, y, w: 4.3, h: 0.3, fontSize: 13, color: C.background2 });
  s.addImage({ path: A(img), x: 5.2, y: y + 0.32, w: 4.3, h, objectName: label });
};
strip(1.15, "Gray code  ·  10 images", "gray10.png", 1.2);
strip(2.75, "Phase shifting  ·  4 images, but ambiguous", "sin4.png", 0.75);
T(s, "4 images  ·  what is best for MY projector and camera?", { x: 5.2, y: 3.95, w: 4.3, h: 0.3, fontSize: 13,
  color: C.accent1, bold: true });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.2, y: 4.27, w: 4.3, h: 0.6, rectRadius: 0.06,
  fill: { color: C.accent5 }, line: { color: C.accent1, width: 1.5, dashType: "dash" }, objectName: "unknown patterns" });
T(s, "?", { x: 5.2, y: 4.27, w: 4.3, h: 0.6, align: "center", valign: "middle", fontSize: 26, bold: true, color: C.accent1 });
s.addNotes("Structured light finds, for every camera pixel, which projector column lit it. From that we get depth, " +
  "just like in stereo. Classic codes like Gray code work very well, but they need ten or more images. " +
  "If we only want four images, for example to scan faster, it is not obvious what to project, and the best answer " +
  "depends on the specific projector and camera.");

// 3. Idea
pres.addSection({ title: "Method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Idea: train the patterns on the real hardware", { placeholder: "title" });
const steps = ["Project the 4 patterns", "Capture images", "Decode (ZNCC) and compare with ground truth", "Update the patterns with the gradient"];
steps.forEach((t, i) => {
  const x = 0.5 + i * 2.3;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.15, w: 1.95, h: 1.05, rectRadius: 0.08,
    fill: { color: i === 3 ? C.accent1 : C.accent5 }, line: { color: i === 3 ? C.accent1 : C.accent5 },
    objectName: "step " + (i + 1) });
  T(s, t, { x: x + 0.1, y: 1.15, w: 1.75, h: 1.05, align: "center", valign: "middle", fontSize: 14, bold: true,
    color: i === 3 ? C.text1 : C.background1 });
  if (i < 3) s.addShape(pres.shapes.LINE, { x: x + 1.97, y: 1.675, w: 0.31, h: 0,
    line: { color: C.background2, width: 2, endArrowType: "triangle" } });
});
T(s, "repeat about 400 times", { x: 0.5, y: 2.3, w: 8.85, h: 0.3, align: "right", fontSize: 12, italic: true,
  color: C.background2 });
card(s, 0.5, 2.75, 5.1, 2.15, "optical Jacobian card");
T(s, "The key trick: measure the gradient optically", { x: 0.7, y: 2.88, w: 4.7, h: 0.35, fontSize: 16, bold: true,
  color: C.accent1 });
bullets(s, [
  "Project a slightly changed pattern and see how the image changes",
  "This gives ∂image / ∂pattern without any model of blur, gamma or noise",
  "So the patterns adapt to the real projector and camera",
], { x: 0.7, y: 3.33, w: 4.7, h: 1.5, fontSize: 14 });
T(s, "start: random", { x: 5.95, y: 2.75, w: 3.5, h: 0.28, fontSize: 12, color: C.background2 });
s.addImage({ path: A("random4.png"), x: 5.95, y: 3.03, w: 3.5, h: 0.75, objectName: "random patterns" });
T(s, "after training: learned", { x: 5.95, y: 3.88, w: 3.5, h: 0.28, fontSize: 12, color: C.accent1, bold: true });
s.addImage({ path: A("learned4.png"), x: 5.95, y: 4.16, w: 3.5, h: 0.75, objectName: "learned patterns" });
s.addNotes("The paper treats the four patterns as trainable parameters, like the weights of a neural network. " +
  "Each step projects the patterns, captures images, decodes them, and compares the result with a ground-truth " +
  "correspondence. To get the gradient we need to know how the image changes when a pattern changes. Instead of " +
  "modelling the optics, the method simply measures it: it projects slightly changed patterns and looks at the " +
  "difference. Because of this optical Jacobian, the patterns adapt to the real system automatically.");

// 4. Setup
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("My setup", { placeholder: "title" });
const M = (f) => path.join(ROOT, "media", f);
s.addImage({ path: M("rig_photo.jpg"), x: 0.5, y: 1.05, w: 2.7, h: 3.6, objectName: "rig photo" });
s.addMedia({ type: "video", path: M("rig_projecting.mp4"), x: 3.4, y: 1.05, w: 2.025, h: 3.6,
  cover: "data:image/jpeg;base64," + fs.readFileSync(M("rig_projecting_poster.jpg")).toString("base64"),
  objectName: "video: rig projecting patterns" });
s.addMedia({ type: "video", path: M("rig_board_to_rig.mp4"), x: 5.6, y: 1.05, w: 2.025, h: 3.6,
  cover: "data:image/jpeg;base64," + fs.readFileSync(M("rig_board_to_rig_poster.jpg")).toString("base64"),
  objectName: "video: board and rig" });
T(s, "Camera on tripod, projector, laptop", { x: 0.5, y: 4.7, w: 2.7, h: 0.25, fontSize: 10, color: C.background2 });
T(s, "Projecting a pattern", { x: 3.4, y: 4.7, w: 2.1, h: 0.25, fontSize: 10, color: C.background2 });
T(s, "Textured board", { x: 5.6, y: 4.7, w: 2.1, h: 0.25, fontSize: 10, color: C.background2 });
const facts = [["960", "projector columns"], ["640 × 424", "camera live view (USB)"],
  ["40", "ground-truth patterns"], ["Python", "+ PyTorch, with Claude Code"]];
facts.forEach(([big, small], i) => {
  const y = 1.05 + i * 0.85;
  card(s, 7.85, y, 1.65, 0.75, "fact " + (i + 1));
  T(s, [{ text: big, options: { fontSize: 18, bold: true, color: C.accent1, breakLine: true } },
    { text: small, options: { fontSize: 10 } }], { x: 7.95, y, w: 1.5, h: 0.75, valign: "middle" });
});
s.addNotes("Here is my setup: a consumer projector on the desk, a Nikon D3500 on a tripod controlled over USB from " +
  "my laptop, and a wall covered with a printed random texture to train on. Objects go on the shelf in front of it. " +
  "I wrote the software with the help of Claude Code, an AI coding assistant: projector and camera control, the optical Jacobian, the decoder, and a " +
  "phase-shifting ground truth with 40 patterns.");

// 5. Training
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Training: 14% → 65% in four minutes", { placeholder: "title" });
s.addMedia({ type: "video", path: R("exp2_iso400_avg2/viz/optimization.mp4"), x: 0.5, y: 1.05, w: 5.6, h: 3.15,
  cover: b64(A("train_cover.png")), objectName: "training video" });
T(s, "Patterns, captured image and error map during training (green: correct column)", { x: 0.5, y: 4.27, w: 5.6,
  h: 0.4, fontSize: 11, color: C.background2 });
const curve = JSON.parse(fs.readFileSync(A("exp2_curve.json")));
s.addChart(pres.charts.LINE, [{ name: "Exact correspondence (%)", labels: curve.map((p) => String(p[0])),
  values: curve.map((p) => p[1]) }], {
  x: 6.3, y: 1.0, w: 3.25, h: 2.45, chartColors: [HEX.accent1], lineSize: 2, lineDataSymbol: "none",
  showTitle: true, title: "Pixels with the exact column (%)", titleFontSize: 11, titleColor: HEX.lt1,
  titleFontFace: "+mn-lt", valAxisMinVal: 0, valAxisMaxVal: 80, valAxisMajorUnit: 20,
  catAxisLabelColor: HEX.lt2, valAxisLabelColor: HEX.lt2, catAxisLabelFontSize: 9, valAxisLabelFontSize: 9,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFrequency: 10,
  valGridLine: { color: "333333", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
  showCatAxisTitle: true, catAxisTitle: "iteration", catAxisTitleColor: HEX.lt2, catAxisTitleFontSize: 9,
  catAxisLineShow: false, valAxisLineShow: false,
});
card(s, 6.3, 3.6, 3.25, 1.07, "ablation card");
T(s, [{ text: "Without the optical gradient", options: { breakLine: true, bold: true } },
  { text: "simulation: 31% instead of 87%", options: { color: C.accent1, bold: true } }],
  { x: 6.45, y: 3.68, w: 3.0, h: 0.9, fontSize: 14, valign: "middle" });
s.addNotes("This is training on the real system. The patterns start random, and the error map turns green quickly: " +
  "from 14 percent of pixels at exactly the right column to about 65 percent after about 40 iterations, which is four " +
  "minutes. In simulation I also trained without the measured gradient, and accuracy dropped from 87 to 31 percent, " +
  "so the optical Jacobian really is the key part.");

// 6. Unseen scenes chart
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Best 4-image code on every unseen scene", { placeholder: "title" });
const scenes = [["scene1.png", "Cap"], ["scene2.png", "Mugs"], ["scene3.png", "Figures"], ["scene5.png", "Dark hat"],
  ["scene6.png", "Plane"]];
scenes.forEach(([img, name], i) => {
  s.addImage({ path: A(img), x: 0.5 + i * 1.82, y: 1.0, w: 1.7, h: 0.83, objectName: name + " photo" });
});
s.addChart(pres.charts.BAR, [
  { name: "Learned (4 images)", labels: scenes.map((x) => x[1]), values: [48.6, 68.4, 52.6, 34.9, 95.8] },
  { name: "Random (4)", labels: scenes.map((x) => x[1]), values: [46.8, 51.7, 37.4, 19.6, 74.8] },
  { name: "Micro phase shifting (4)", labels: scenes.map((x) => x[1]), values: [38.8, 25.8, 33.7, 13.0, 31.5] },
  { name: "Gray code (12 images)", labels: scenes.map((x) => x[1]), values: [78.3, 88.9, 89.2, 93.0, 99.5] },
], {
  x: 0.4, y: 1.9, w: 9.2, h: 3.1, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
  chartColors: [HEX.accent1, HEX.accent3, HEX.accent4, HEX.accent2],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 8, dataLabelColor: HEX.lt2,
  dataLabelFormatCode: "0.0", dataLabelFontFace: "+mn-lt",
  valAxisHidden: true, valAxisMaxVal: 105, valGridLine: { style: "none" }, catGridLine: { style: "none" },
  catAxisLabelColor: HEX.lt1, catAxisLabelFontSize: 11, catAxisLabelFontFace: "+mn-lt", catAxisLineShow: false,
  showLegend: true, legendPos: "t", legendColor: HEX.lt2, legendFontSize: 10, legendFontFace: "+mn-lt",
  showTitle: false,
});
T(s, "% of object pixels within 1 column of the ground truth", { x: 6.6, y: 5.0, w: 3.0, h: 0.25, fontSize: 9,
  color: C.background2, align: "right" });
s.addNotes("Then I tested on scenes the system never saw: a cap, mugs, small figures, a very dark hat, and a slanted " +
  "plane. Among all codes with four images, the learned patterns, in orange, are the best on every scene, usually " +
  "15 to 20 points ahead of random patterns. To be fair, a 10-bit Gray code with twelve images, in blue, is still " +
  "better. The method is about getting the most out of very few patterns.");

// 7. Plane
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("On a plain surface: almost as good as 12 images", { placeholder: "title" });
s.addImage({ path: A("plane.png"), x: 0.5, y: 1.05, w: 4.2, h: 3.64, objectName: "slanted plane" });
T(s, "Slanted grey cardboard; magenta = scored pixels", { x: 0.5, y: 4.75, w: 4.2, h: 0.25, fontSize: 10,
  color: C.background2 });
const stats = [["96%", "Learned patterns", "4 images", C.accent1], ["99.5%", "Gray code", "12 images", C.accent2],
  ["75%", "Random patterns", "4 images", C.background2]];
stats.forEach(([big, name, imgs, col], i) => {
  const y = 1.05 + i * 1.25;
  card(s, 5.1, y, 4.4, 1.05, name + " card");
  T(s, big, { x: 5.25, y, w: 1.9, h: 1.05, valign: "middle", fontSize: 34, bold: true, color: col });
  T(s, [{ text: name, options: { breakLine: true, bold: true } }, { text: imgs + "  ·  within 1 column",
    options: { color: C.background2, fontSize: 12 } }], { x: 7.2, y, w: 2.2, h: 1.05, valign: "middle", fontSize: 15 });
});
s.addNotes("The plane shows the best case. On this plain grey surface the four learned patterns put 96 percent of " +
  "pixels within one column, very close to the twelve-image Gray code at 99.5, while random patterns only reach 75. " +
  "Where the learned patterns decode, the surface is also just as flat as with Gray code.");

// 8. 3D mugs
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("3D output: mugs", { placeholder: "title" });
s.addMedia({ type: "video", path: R("scene2_cups/3d_exp2_iso400_avg2_best.mp4"), x: 0.9, y: 0.95, w: 7.6, h: 4.275,
  cover: b64(R("scene2_cups/3d_exp2_iso400_avg2_best_still.png")), objectName: "3D video mugs" });
s.addNotes("Here is the 3D output. On the left is the ground truth from 40 patterns, on the right the result from just " +
  "four learned patterns. The shape of the mugs and the handles is clearly there, with some holes where decoding " +
  "fails, like the dark logos and the shadowed edges. Depth is relative to the wall, because I did not calibrate " +
  "the system.");

// 9. 3D figures
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("3D output: figures", { placeholder: "title" });
s.addMedia({ type: "video", path: R("scene3_figures/3d_exp2_iso400_avg2_best.mp4"), x: 0.9, y: 0.95, w: 7.6, h: 4.275,
  cover: b64(R("scene3_figures/3d_exp2_iso400_avg2_best_still.png")), objectName: "3D video figures" });
s.addNotes("And the same for the small figures. The two lighter figures come out well; the two dark ones are " +
  "missing, even in the ground truth, because they reflect almost no light.");

// 10. Limits
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Where it struggles", { placeholder: "title" });
card(s, 0.5, 1.05, 4.35, 3.15, "dark surfaces card");
T(s, "Dark surfaces", { x: 0.7, y: 1.15, w: 4.0, h: 0.4, fontSize: 18, bold: true });
s.addImage({ path: A("hat.png"), x: 0.7, y: 1.6, w: 2.35, h: 1.53, objectName: "dark hat" });
T(s, [{ text: "35%", options: { color: C.accent1, bold: true, fontSize: 26, breakLine: true } },
  { text: "learned, 4 images", options: { fontSize: 11, color: C.background2, breakLine: true } },
  { text: "93%", options: { color: C.accent2, bold: true, fontSize: 26, breakLine: true } },
  { text: "Gray code, 12 images", options: { fontSize: 11, color: C.background2 } }],
  { x: 3.25, y: 1.55, w: 1.5, h: 1.7 });
T(s, "Too little light to tell 960 columns apart from 4 grey values; Gray code only needs bright or dark.",
  { x: 0.7, y: 3.3, w: 3.95, h: 0.8, fontSize: 13 });
card(s, 5.15, 1.05, 4.35, 3.15, "defocus card");
T(s, "Projector out of focus", { x: 5.35, y: 1.15, w: 4.0, h: 0.4, fontSize: 18, bold: true });
s.addImage({ path: A("defocus_stripes.png"), x: 5.35, y: 1.6, w: 2.35, h: 0.86, objectName: "stripes sharp vs blurred" });
T(s, "sharp (top) vs blurred (bottom)", { x: 5.35, y: 2.5, w: 2.35, h: 0.25, fontSize: 10, color: C.background2 });
T(s, [{ text: "96 → 50%", options: { color: C.accent1, bold: true, fontSize: 22, breakLine: true } },
  { text: "learned", options: { fontSize: 11, color: C.background2, breakLine: true } },
  { text: "99.5 → 89%", options: { color: C.accent2, bold: true, fontSize: 22, breakLine: true } },
  { text: "Gray code", options: { fontSize: 11, color: C.background2 } }],
  { x: 7.85, y: 1.55, w: 1.6, h: 1.7 });
T(s, "The patterns were tuned for the sharp projector. The fix is to re-train under the new focus (future work).",
  { x: 5.35, y: 3.3, w: 3.95, h: 0.8, fontSize: 13 });
s.addNotes("There are two clear weak points. On very dark surfaces, like this black hat, four grey values are not " +
  "enough to tell 960 columns apart, and accuracy drops to about 35 percent, while Gray code, which only needs to " +
  "decide bright or dark, keeps 93. And when I blurred the projector after training, the learned patterns dropped " +
  "from 96 to 50 percent. They were tuned for the sharp projector, so the natural fix is to simply re-train, which " +
  "is exactly what this method is designed for.");

// 11. Takeaways
pres.addSection({ title: "Wrap-up" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Wrap-up" });
s.addText("Takeaways", { placeholder: "title" });
const take = [
  ["Optical SGD works on cheap hardware", "Best 4-image code on every scene; 96% on a plane"],
  ["The measured gradient is the key", "Without it: 31% instead of 87% in simulation"],
  ["Limits: dark surfaces, changed optics", "Re-training under defocus and metric calibration are next"],
];
take.forEach(([h, d], i) => {
  const y = 1.15 + i * 1.2;
  s.addShape(pres.shapes.OVAL, { x: 0.5, y: y + 0.1, w: 0.6, h: 0.6, fill: { color: C.accent1 }, line: { color: C.accent1 },
    objectName: "number " + (i + 1) });
  T(s, String(i + 1), { x: 0.5, y: y + 0.1, w: 0.6, h: 0.6, align: "center", valign: "middle", fontSize: 20, bold: true,
    color: C.text1 });
  T(s, [{ text: h, options: { bold: true, fontSize: 18, breakLine: true } },
    { text: d, options: { fontSize: 13, color: C.background2 } }], { x: 1.3, y, w: 4.4, h: 0.95, valign: "middle" });
});
s.addImage({ path: R("scene3_figures/3d_exp2_iso400_avg2_best_still.png"), x: 5.9, y: 1.4, w: 3.6, h: 2.025,
  objectName: "3D still of the figures" });
T(s, "Thanks for watching!", { x: 5.9, y: 3.6, w: 3.6, h: 0.4, fontSize: 18, bold: true, color: C.accent1, align: "right" });
s.addNotes("To sum up: optical SGD works on a cheap projector and camera and gives the best four-image patterns I " +
  "tested, nearly matching a twelve-image code on plain surfaces. The optically measured gradient is what makes it " +
  "work. Its weak points are dark surfaces and changes to the optics after training, and the next steps would be to " +
  "re-train under defocus and to calibrate the system for metric depth. Thanks for watching!");

(async () => {
  const out = path.join(__dirname, "osgd_talk.pptx");
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
