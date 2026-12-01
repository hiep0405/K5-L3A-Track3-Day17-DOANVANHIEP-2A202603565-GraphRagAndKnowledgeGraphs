# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Đoàn Văn Hiệp · **MSSV:** 2A202603565 · **Provider / model:** `LLM_PROVIDER=openai` trỏ vào **Ollama chạy local** (`http://localhost:11434/v1`, GPU RTX 3050 6GB), `MODEL_STRONG=MODEL_FAST=qwen2.5:3b` (bản `num_ctx=16384`). Generator, extractor, compiler và judge đều là cùng một model 3B. Chi phí thật = 0; cột USD dùng **giá tham chiếu** của gpt-4o-mini ($0.15 / $0.60 per 1M token) để so sánh giữa các hệ thống.

## 0. Đọc repo (mục 0.1)

1. **Công bằng:** mọi hệ thống gọi cùng `llm.chat()` (cùng provider, cùng `MODEL_STRONG`, cùng `max_tokens`) và cùng `flat_rag.generate()` với `ANSWER_SYSTEM`; chỉ *ngữ cảnh* khác nhau. Cache theo hash nội dung phát lại cả latency gốc, nên chạy lại không làm lệch số đo. **Token của thread song song:** mỗi thread có `Usage` riêng (thread-local); `llm.imap()` reset bộ đếm ở thread con và khi xong mỗi item thì `_merge` vào `Usage` của thread gọi (có lock). Benchmark chạy mỗi câu trong một thread, `run_one` reset trước và đọc sau khi hệ thống chạy, rồi mới gọi judge, nên chi phí judge không tính vào hệ thống.
2. **Metadata một trang:** `url, title, section, prev, next, links, symbols` (front-matter) + `slug` (tên file) + `markdown`. `prev/next` → cạnh `NEXT` (Part 5) và gợi ý "next page" trong tool `follow_links` (Part 3); `links` → cạnh `LINKS_TO` (Part 5) và tool `follow_links` (Part 3); `symbols` → cạnh `MENTIONS`/`MEMBER_OF` (Part 5), từ đó seed theo symbol trong GraphRAG (Part 6) và lớp `RELATED`.
3. **Loại câu hỏi** (25 câu): single_hop 13, multi_hop 4, cross_component 3, aggregation 2, unanswerable 2, conflict 1. Dự đoán trước khi chạy: flat thua ở **conflict** (q11, chọn một phía), **cross_component** và **multi_hop** (thông tin nằm ở 2–3 trang, top-6 chunk dễ thiếu một phía).

## 1. Khám phá corpus

| Section | Số trang | | Section | Số trang |
|---|---|---|---|---|
| timeline-js | 24 | | basics | 8 |
| timeline-react | 21 | | best-practices | 7 |
| examples | 13 | | integrations | 6 |
| features | 12 | | about | 5 |
| installing | 10 | | graph-nexus / site | 3 / 1 |

Tổng 110 trang, ~444K ký tự. Dài nhất: `graph-nexus-timeline-js-api` (41.2K ký tự), `timeline-react-api` (34.8K), `graph-nexus-api` (19.0K). Ngắn nhất: `examples-teammessages` (105), `examples-projecttimeline` (119), `examples-servicemap` (121). **16 cặp gần trùng** (Jaccard shingle 5 từ ≥ 0.5, khác section), tất cả là `timeline-react-*` ↔ `timeline-js-*`. 266 symbol khác nhau; 76/110 trang không có symbol nào. Top symbol: `Chart.load` (12 trang), `Chart.layout` (10), `Chart.foreground` (8), `Chart.merge`/`Chart.options`/`Graph.neighbours`/`Chart.setProperties`/`Chart.expand` (6). Trang được link tới nhiều nhất: `graph-nexus-api` (37).

**Nhận xét:** (i) 16/45 trang timeline là bản sao, nên top-k chunk dễ bị lấp bởi hai bản của cùng một nội dung; (ii) câu trả lời nhiều câu nằm rải ở 2–3 trang (14/23 câu có gold là 1 trang, 9 câu cần 2–3 trang); (iii) có mâu thuẫn thật (PDF export: "không phụ thuộc" ở trang PDF Export, "dùng PDFKit" ở Security/Third-party Libraries); (iv) ba trang API rất dài và chứa mọi symbol, nên kéo BM25 về phía chúng.

## 2. Chunking, BM25, flat RAG

Gold page có nằm trong top-6 trang của retriever không (BM25, không embedding), đo trên cả 23 câu có gold:

| Câu hỏi | Gold page | `fixed` top-6 | `heading` top-6 |
|---|---|---|---|
| q01 webGLSupport | integrations-webgl | 1/1 | 1/1 |
| q06 self links + PageRank | self-links, graph-centrality | 2/2 | 2/2 |
| q09 combos ↔ map mode | basics-map-mode, basics-combos | 1/2 | 1/2 |
| q10 3D + map mode | features-3d-view, basics-map-mode | 1/2 | 1/2 |
| **q11 PDF (conflict)** | pdf-export, about-security, third-party-libraries | **2/3** | **3/3** |
| q18 deprecation | about-deprecation-process, installing-upgrading | 1/2 | 1/2 |
| **Trung bình 23 câu** | | recall 0.920; đủ gold 19/23 | recall 0.935; đủ gold 20/23 |

`heading` hơn `fixed` không nhiều (chỉ khác ở q11), vì câu hỏi thường gọi đúng tên symbol/tính năng nên cả hai đều trúng trang chính. Ba câu vẫn thiếu gold ở cả hai chiến lược (q09, q10, q18) đều là câu cần 2 trang: đây là giới hạn của truy hồi một lần, không phải của cách cắt chunk.

**Vì sao breadcrumb và tokenizer giúp BM25:** breadcrumb `PDF Export > Dependencies` đưa tên trang và tên mục vào *mọi* chunk, nên một chunk "None. The writer is built in." vẫn khớp truy vấn "PDF export dependency" dù thân chunk không có chữ "PDF". `fixed_chunks` cắt ngang section nên mất ngữ cảnh này. Tokenizer tách `GraphNexus.webGLSupport` thành `graphnexus.webglsupport`, `graphnexus`, `webglsupport`, `web`, `gl`, `support`, nên câu hỏi viết tự nhiên ("check WebGL support") vẫn khớp với tên API viết liền.

## 3. Agentic loop

Trace của cả 25 câu (replay từ cache). Controller là qwen2.5:3b, nên **không câu nào được judge kết luận `sufficient=true`**. Nó cũng **không bao giờ chọn `open_page` hay `follow_links`**, chỉ lặp lại `search` với truy vấn gần như cũ. Kết quả là cả 25 câu đều dừng theo điều kiện **kẹt** (hành động không thêm bằng chứng mới).

| Câu | Số bước | Chuỗi hành động (`[+n]` = số mẩu bằng chứng mới) | Dừng vì |
|---|---|---|---|
| q10 (dừng ngay bước 1) | 1 | `search("3D view map mode combination")[+0]` | kẹt ở bước 1, chỉ còn evidence của search ban đầu |
| q04 (nhiều bước nhất, thay cho `follow_links`) | 3 | `search(open rectangular combo arrangement)[+1]` → `search(open circular combo arrangement)[+1]` → lặp lại `[+0]` | kẹt; mỗi lượt search lấy thêm được đúng phần còn thiếu |
| q24 (unanswerable) | 2 | `search(Nexus license commercial cost)[+3]` → `search(Nexus commercial license cost)[+0]` | kẹt; generator trả "The documentation does not cover this" → điểm 1 |

Không câu nào đi qua nhánh `follow_links` (hành vi của model chứ không phải lỗi code: test `test_agentic_loop_follows_judge` vẫn kiểm nhánh gọi tool). **Chi phí so với flat:** 3.04 lời gọi/câu so với 1.00 (gồm 2.04 lời gọi judge của fast tier), 3019 so với 1006 token vào/câu (~3×), latency 11.0 s so với 7.4 s, trong khi **accuracy bằng nhau (50%)**, bootstrap CI của hiệu số là [−8, +8] pp. Agentic chỉ thắng ở q14 (lượt search thứ hai kéo được trang migration của React) và q21; thua ở q02 và q07. Với controller yếu, vòng lặp chỉ tốn thêm token mà không thêm giá trị; điều kiện "kẹt" là thứ giữ cho chi phí không tăng vô hạn.

## 4. Compiled wiki

- Biên dịch ra 22 trang chủ đề và phát hiện 16 trang gần trùng. **12 dòng `CONFLICT:` đều là mâu thuẫn giả.** Ví dụ: "`CONFLICT: Node.js LTS version is required for the process. [...-with-vue] vs [...-with-plain-javascript]`" (hai trang cùng hướng dẫn cài đặt, không trái nhau), hoặc "`... [graph-nexus-timeline-react-migration] vs None found.`" (model coi chuỗi "None found." là một nguồn).
- **Mâu thuẫn PDF không được phát hiện.** Trang `export.md` ghi "None found". Kiểm tra lại cho thấy lỗi nằm ở bước ghi chú (fast model 3B): `page_notes` của `graph-nexus-features-pdf-export` và `...-third-party-libraries` có **0 fact**, còn `about-security` chỉ có "Nexus has no third-party dependencies in the core library". Vì vậy compiler không bao giờ thấy hai phía. **Kiểm chứng trên trang gốc:** `graph-nexus-features-pdf-export.md:20` viết "None. The PDF writer is built into Nexus, so there is nothing extra to install…"; ngược lại, `graph-nexus-about-security.md:27` viết "Using PDF chart export requires importing PDFKit and optionally SVG-to-PDFKit", `graph-nexus-integrations-third-party-libraries.md:25` viết "PDF export uses PDFKit…", và bảng file trong `graph-nexus-installing-upgrading.md:74` ghi `pdfkit.standalone.js` là "Required for PDF export". Mâu thuẫn có thật, nằm ở 4 trang.
- **Chi phí index wiki** (`out/index_costs.json`): 132 lời gọi (110 ghi chú + 22 bài), 160 534 token vào / 29 473 token ra, 1010 s thời gian LLM, $0.0418 theo giá tham chiếu.

## 5. Knowledge graph

| Lớp | Loại node / quan hệ (số lượng) |
|---|---|
| deterministic (1242 cạnh) | node: Page 110, Section 11, Symbol 266, Object 11 · cạnh: MENTIONS 434, LINKS_TO 347, MEMBER_OF 256, IN_SECTION 110, NEXT 95 |
| llm (278 cạnh) | node thực thể: Feature 110, Library 21, Option 21, Method 9, Value 9, Component 8, Event 5, Mode 4 · cạnh: PART_OF 140, REQUIRES 70, CONFIGURED_BY 34, DEFAULT_IS 17, REPLACED_BY 9, IGNORES 4, ALTERNATIVE_TO 2, INCOMPATIBLE_WITH 2 |
| derived (506 cạnh) | MENTIONED_IN 288, RELATED 218 |

Tổng cộng 585 node / 2027 cạnh (`--no-llm` cho 398 / 1398). Chi phí index graph: 110 lời gọi, 116 705 / 33 638 token, $0.0377.

- **Tỉ lệ triple bị loại** (trên 638 triple model trả về): sai ontology 0.9% (6), sai evidence **54.1%** (345), hỏng định dạng 1.3% (8), giữ lại 43.7% (279). Model 3B hay "trích dẫn" câu không có trong trang, và bộ lọc `evidence_ok` chặn được phần lớn số đó.
- **3 triple hữu ích:** (1) `Nexus -[REQUIRES]-> PDF chart export [graph-nexus-about-security] "Using PDF chart export requires importing PDFKit…"`, giúp graph đưa phía "cần PDFKit" của q11 vào ngữ cảnh; (2) `view3d -[CONFIGURED_BY]-> Chart.options [graph-nexus-features-3d-view]`; (3) `GraphNexus.create -[REQUIRES]-> GraphNexus.setSize [graph-nexus-best-practices-resizing-components]`.
- **Triple sai lọt lưới:** `PDF Export -[PART_OF]-> 3D view [graph-nexus] "3D View is in the Features section"`. Câu trích dẫn có thật trên trang nên `evidence_ok` cho qua, nhưng nó không hề nói PDF Export thuộc 3D view. Bộ lọc chỉ kiểm câu trích có xuất hiện trong trang, không kiểm câu đó có *đỡ* cho quan hệ hay không. `GraphNexus -[REQUIRES]-> Nexus` (trích câu về Node.js) lọt qua theo đúng cách đó.

## 6. GraphRAG

- **q11:** seed = `ent:pdf export`, `ent:nexus` + trang BM25 `third-party-libraries`, `about-security`, `basics-architecture`. Subgraph 99 node / 210 cạnh. Ngữ cảnh có `about-security` và `third-party-libraries` (phía "cần PDFKit", kèm triple REQUIRES ở trên) nhưng **không có `features-pdf-export`** (phía "không phụ thuộc"): gold recall 2/3, và câu trả lời chọn một phía (0.5). Top-6 của flat có **đủ cả 3 trang gold** nhưng generator vẫn chọn phía PDFKit (0.5). Với q11, nút thắt ở flat là generator, còn ở graph là retrieval.
- **Bỏ hub cut-off** (`HUB_DEGREE = ∞`, đo trên cả 25 câu): số node trung bình tăng 158 → 298, số cạnh 390 → 701; gold recall chỉ tăng 0.442 → 0.464; độ dài ngữ cảnh gần như không đổi (~10.2K ký tự, do `MAX_FACTS`/`MAX_PAGES` cắt). Danh sách trang của q11 giữ nguyên. Hub cut-off chủ yếu giữ subgraph gọn (15 hub, ví dụ `page:graph-nexus-api-signatures` có bậc 168, `obj:Chart` 69); bỏ nó đi tốn gấp đôi công duyệt mà hầu như không tăng recall.

## 7. Benchmark

(`out/benchmark.md`; generator = judge = qwen2.5:3b; cost theo giá tham chiếu $0.15 / $0.60)

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 22% | 0% | 4.26 | 1.0 | 52 / 64 | 0.0000 | 0 |
| flat | 50% | 93% | 7.45 | 1.0 | 1006 / 52 | 0.0002 | 0 |
| agentic | 50% | 96% | 10.95 | 3.0 | 3019 / 130 | 0.0005 | 0 |
| wiki | 18% | 20% | 4.10 | 1.0 | 1584 / 22 | 0.0003 | 0 |
| graph | 36% | 44% | 5.02 | 1.0 | 2567 / 55 | 0.0004 | 0 |
| hybrid | 44% | 94% | 3.69 | 1.0 | 2859 / 54 | 0.0005 | 0 |

1. **Thắng theo loại câu:**
   - **single_hop (13 câu): flat 50%**, agentic 46%.
   - **multi_hop (4): hybrid 62%**. Dẫn chứng q06 (self links và PageRank): hybrid đạt 1.0 nhờ có cả fact từ graph lẫn passage của `graph-centrality`; flat chỉ 0.5.
   - **cross_component (3): agentic 50%**. Dẫn chứng q14: lượt search thứ hai lấy được cả hai trang migration nên đạt 0.5, flat đạt 0.
   - **conflict (q11): không hệ nào báo được mâu thuẫn**, tốt nhất là 0.5.
   - **unanswerable:** mọi hệ có retrieval đều 100%, trừ wiki 50%. Ở q25 wiki "bịa" ra các bước cài Svelte từ bài wiki chung chung.
   - **Dự đoán ở mục 0.3** (flat thua ở conflict/cross_component): đúng với cross_component; với conflict thì *mọi* hệ đều thua.
2. **Recall có giải thích accuracy không:** chỉ một chiều. Recall thấp kéo accuracy xuống: wiki có recall 20% / accuracy 18%; graph có accuracy 23% ở câu recall<1, so với 44% ở câu recall=1. Nhưng recall cao **không** đảm bảo đúng: flat có recall=1 ở 20/23 câu mà accuracy ở nhóm đó chỉ 45%. Ví dụ q11: flat đủ 3/3 trang gold nhưng vẫn chọn một phía. Ở mức model 3B, nút thắt là generator chứ không còn là retrieval.
3. **Điểm hoà vốn:** N\* = chi phí index / (cost/q của flat − cost/q của hệ thống), chỉ có nghĩa khi mẫu số dương. Ở đây wiki ($0.00025/q) và graph ($0.00042/q) đều **đắt hơn flat ($0.00018/q) ở mỗi câu**, vì ngữ cảnh của chúng dài hơn (1584 / 2567 so với 1006 token vào), và lại kém chính xác hơn. Vậy **không bao giờ hoà vốn**: chi phí index $0.0418 (wiki) / $0.0377 (graph) là chi phí chìm. Wiki chỉ có lợi nếu ngữ cảnh mỗi câu ngắn hơn flat *và* accuracy không thấp hơn, mà cả hai điều kiện đều không đạt.
4. **Kiểm tra tay 5 câu:** đồng ý với judge về **điểm** ở **4/5** câu:
   - flat q11 = 0.5 (chọn một phía, đúng luật đặc biệt);
   - graph q09 = 0.5 (thiếu ý "không mở được combo trong map mode");
   - agentic q18 = 0.5 (thiếu ý "major release ~1 năm/lần");
   - hybrid q13 = 0.5 (có "the lens" nhưng thiếu danh sách API bị bỏ);
   - **không đồng ý wiki q07**: judge cho 0, mình cho 0.5, vì câu trả lời đúng ở PageRank và eigencentrality, chỉ sai ở betweenness.

   Tuy nhiên **lý do** judge đưa ra sai sự thật ở 4/5 câu (q09, q18, q07, q13), ví dụ q18 nói "six months notice không có trong đáp án" trong khi đáp án có ghi. Phân bố điểm lệch hẳn về 0.5: 82/150 kết quả là 0.5, chỉ 14 là 1.0, và 9 trong số 1.0 đó đến từ shortcut từ chối, không qua judge. Judge 3B có xu hướng "chọn giữa" nên kéo các hệ thống về gần nhau. Judge cùng model với generator có thể ưu ái văn phong của chính nó (Panickssery et al., 2024) và ưu tiên câu dài (Zheng et al., 2023). Cần một judge độc lập và mạnh hơn mới tin được các chênh lệch nhỏ.
5. **Có ý nghĩa thống kê không** (bootstrap 1000 lần, CI 95%):
   - Chênh lệch đáng tin: flat − wiki **+32 pp [+18, +46]**, flat − graph **+14 pp [+4, +24]**, flat − closed_book **+28 pp [+16, +42]**.
   - Chưa đủ bằng chứng: agentic − flat **0 [−8, +8]**, flat − hybrid **+6 [−2, +14]**, graph − hybrid −8 [−20, +4].
   - Với 25 câu, chênh dưới khoảng 10–15 pp thì chưa phân biệt được. Nhóm `multi_hop + cross_component + conflict` (8 câu): hybrid 43.8%, graph 37.5%, flat 43.8%, nên **không đạt bonus** "graph thắng ≥ 15 pp".

**Giới hạn:**
- Chỉ có 25 câu và một lần chạy. Ollama không cố định seed nên chạy lại có thể khác; cache giữ kết quả lần này.
- Generator, extractor, compiler và judge đều là **cùng một model 3B chạy local**, nên số tuyệt đối thấp và judge không đáng tin ở mức chi tiết.
- Giá là **giá tham chiếu** (gpt-4o-mini), chi phí thật bằng 0. Latency đo trên GPU laptop với 4 slot song song, nên các hệ chạy cùng lúc ảnh hưởng latency của nhau.
- Một lần thử trước với Groq (gpt-oss) bị dừng vì hết quota. Không dùng kết quả nào của lần đó, mọi index đều được build lại bằng qwen2.5:3b.

## 8. Khuyến nghị

> *"Với một bộ tài liệu SDK thật của công ty, tôi sẽ chọn **flat RAG (BM25 trên heading chunk có breadcrumb) làm mặc định**, và chỉ thêm hybrid graph cho câu nhiều bước, vì trên số liệu của tôi flat cho accuracy cao nhất (50%) với chi phí thấp nhất ($0.00018/câu, 1 lời gọi)."*

Wiki và graph phụ thuộc rất nặng vào chất lượng model lúc index. Với model 3B, bước ghi chú làm rơi đúng các fact quan trọng (trang PDF Export có 0 fact), nên wiki chỉ còn 18% và không bao giờ hoà vốn. Agentic chỉ đáng dùng khi controller đủ mạnh để biết lúc nào đã đủ bằng chứng; ở đây nó tốn gấp 3 token mà không thêm điểm. Lớp deterministic của graph thì miễn phí và vẫn hữu ích (hybrid đạt 62% ở multi_hop), nên đáng giữ. Phần trích triple và wiki chỉ nên đầu tư khi có model index mạnh *và* các câu hỏi thật cần tổng hợp nhiều trang hoặc phát hiện mâu thuẫn. Trước khi kết luận, phải đo lại với judge độc lập.
