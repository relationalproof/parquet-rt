# parquet-rt

[![Rattle](https://img.shields.io/badge/Rattle-3237c1496-5845a0)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![Parquet format reference](https://img.shields.io/badge/Parquet%20spec-2.14.0-006b8f)](https://github.com/apache/parquet-format/tree/apache-parquet-format-2.14.0)
[![arrow-rs benchmark](https://img.shields.io/badge/arrow--rs-60.2.0-orange)](results/README.md)
![Target](https://img.shields.io/badge/target-Linux%20x86__64-465260)

An experimental in-memory Apache Parquet reader and writer in Rattle. Includes checked contracts, cross-reader tests and reproducible arrow-rs benchmarks.

用 [Rattle](https://github.com/anthropics/rattle) 實作的記憶體內 Parquet reader / writer PoC。函式庫和 CLI 都由 Rattle 編譯。[Rattle 建置指南](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) 說明如何從原始碼建立編譯器。

[實測結果與原始數據](results/README.md) 包含預設配置、重用輸出緩衝區、調整 glibc 三組比較。

## 範圍

- 平面表格，任意多個具名、必填、無 logical type 的 `INT64` 欄位。支援空表、多個 row group、每欄多個 data page。
- 寫入 Parquet v1、Data Page V1、PLAIN、小端序、未壓縮。實作 Compact Protocol、schema、footer、column chunk 和 page header。
- 讀取支援 metadata version 1 / 2、V1 / V2 空頁和非空頁、INT32 無損擴展為 i64，並驗證頁面附帶的 CRC32。讀取器要求遞增的 Thrift field id、檔內依 schema 順序排列且不重疊的 chunks。可跳過統計資訊等選用欄位。未支援 null、巢狀型別、dictionary、壓縮、加密、投影或串流。僅用於可信的測試資料。
- [plain.rt](parquet/src/plain.rt) 用原生 Rattle 處理 PLAIN 整數，`page_size` 有 AnTT 合約，驗證正值與 signed i32 大小上限。[bounds.rt](parquet/src/bounds.rt) 驗證版本判斷與範圍檢查。其餘模組使用 Rattle 的 `dialect(Rust)`，保留執行期邊界與溢位檢查。Bazel 啟用 Rattle 證明檢查，完整 Parquet 語意由測試覆蓋，未作端到端形式化證明。

## 使用

在 Bazel 的 Rattle target 加上 `//parquet` 和 `@rattle//library/std` 依賴。API 都回傳 `Result<_, &'static str>`。每個欄位用 `Vec<i64>` 擁有資料，欄名須非空且唯一，所有欄長度一致。

```rust
#![dialect(Rust)]
use parquet::{Column, decode, encode};

fn main() {
    let cols = vec![Column { name: "value".to_string(), values: vec![-7, 0, 42] }];
    let bytes = encode(&cols, 131072, 16384).unwrap(); // group rows, page rows
    let table = decode(&bytes).unwrap();
    assert_eq!(table[0].values, cols[0].values);
}
```

需要重用記憶體時可用 `encode_into(&cols, group_rows, page_rows, &mut bytes)` 和 `decode_into(&bytes, &mut cols)`。結果寫入原來的 `Vec`，讀取時依欄位位置重用配置。若操作失敗，輸出可能不完整，請丟棄其內容。

## 重跑

將本 repo 與 `anthropics/rattle` 放在同一層目錄。使用 x86-64 Linux、Python 3.9+、Cargo 和已建置的 `../rattle/rattle/build/rattle`。腳本優先用同目錄的 Bazel，亦可設定 `BAZEL`。

```sh
./run.sh --check-only
./run.sh --cpu 6 --csv samples.csv
./run.sh --cpu 6 --reuse --csv reuse.csv
```

省略 `--cpu` 會使用程序允許的第一顆邏輯 CPU。只建 Rattle 時可跑 `../rattle/rattle/build/bazel test //cli:pqrt //parquet:parquet_test`。CLI 使用無 header、column-major 的 little-endian i64 檔，每次呼叫印出每輪的奈秒數，只輸出最後一輪結果。

```sh
# 將兩個欄位的 raw 檔寫成 Parquet，再解回相同順序的 raw 檔
bazel-bin/cli/pqrt write input.raw output.parquet 1 2 131072 16384
bazel-bin/cli/pqrt read output.parquet decoded.raw 1
cmp input.raw decoded.raw
```

基準數據取自 [PoC 基線](https://github.com/relationalproof/parquet-rt/tree/2f76815)，後續讀取器已擴充。

## 測試與計時方式

[bench.py](bench.py) 用固定種子產生資料，包含 i64 兩端、0、±1 和隨機位元。每組資料經過三個 writer 與三個 reader 的九種配對，逐位元組比較解碼結果。[arrow-rs 程式](arrow/src/main.rs) 另外檢查欄名、型別、必填層級、row group 和每個 data page 的實際筆數、編碼、壓縮及統計資訊設定。`--check-only` 跑四組邊界案例，完整 benchmark 再跑五組效能案例。

- **Rattle** 使用 O3、whole program。**typed** 使用 arrow-rs 的 `SerializedFileReader`、`SerializedFileWriter`、`Int64Type`，同樣產出具體的 i64 向量，是主要對照。**Arrow** 使用 `ParquetRecordBatchReaderBuilder` 與 `ArrowWriter`，讀取 batch 上限為整表列數。兩個 Rust 路徑均為 Cargo release。
- 所有 reader 均讀取同一份 typed writer 產生的檔案。writer 使用相同的原始值、row group 和 page 大小，關閉 dictionary、統計資訊、offset index 及 Arrow schema metadata。輸出預留容量均為原始位元組數加 1/128 和 4096 bytes。各實作的 footer 仍略有不同。
- 計時含讀取 metadata、建立 reader / writer、配置輸出及完整編解碼。排除程序啟動、檔案 I/O、建立輸入欄位和 Rust schema / properties、結果釋放、驗證。預設每次重建輸出，前一份在下一次計時前釋放。使用 `--reuse` 時只比較 Rattle 與 typed，兩邊重用輸出向量，仍每次重新建立 reader / writer。未統一各自的 allocator。
- 單執行緒，三輪輪替執行順序，每輪各自啟動程序，暖身 6 次再量 12 次。表格採 36 筆中位數，吞吐量以未壓縮資料量計。CSV 保留暖身，分析時篩選 `warmup == 0`。小資料會受快取影響，數字不能直接當作磁碟吞吐量。
