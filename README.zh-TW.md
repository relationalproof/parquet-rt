# parquet-rt

[English](README.md)

用 [Rattle](https://github.com/anthropics/rattle) 實作的記憶體內 Parquet reader / writer PoC。函式庫和 CLI 都由 Rattle 編譯。[Rattle 建置指南](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) 說明如何從原始碼建立編譯器。

[配置器與重用實測](reports/allocators.md) · [基準測試](reports/performance.md) · [早期配置器對照](results/README.md) · [逐條規格清單](reports/requirements.md) · [規格追蹤](reports/coverage.md) · [規格行為](reports/behavior.md) · [相容性](reports/compatibility.md) · [證明範圍](reports/verification.md)

## 範圍

[規格追蹤](reports/coverage.md) 列出固定版 Thrift 的 239 個欄位、列舉值及 union 分支，每一項都有讀取與寫入測試連結。測試透過 [thriftpy2](conformance/idl.py) 獨立讀取 Apache IDL，逐項核對指定案例。[逐條規格清單](reports/requirements.md) 另列出正文與 Thrift 註解中的 MUST、SHALL、SHOULD，標示讀寫證據、缺口及適用範圍。條文出現次數包含重述與範例，無法直接換算成規格相容率。[維護方式](conformance/requirements.md)

- 整數 API 支援平面 INT32、INT64。原有的 `encode` 寫入必填 INT64、Data Page V1。新增的 `encode_table(&cols, &fields, group_rows, page_rows)` 寫入可含空值的混合整數欄位、V2、頁面 CRC32、欄位統計與頁面索引。兩者預設使用未壓縮 PLAIN。`encode_table_compressed` 最後一個參數可指定 `Compression::Snappy`、`Compression::Gzip`、`Compression::Lzo`、`Compression::Brotli`、`Compression::Zstd` 或 `Compression::Lz4Raw`，只壓縮能縮小的 V2 頁面。
- `DenseMatrix::read(file)` 先按檔案順序核對 chunk 範圍，再按欄解碼所有 row group 的必填 INT32 及 INT64。結果存入單一 `Vec<i64>`，可用 `matrix.column(i)` 借用指定欄。再次讀取會重用 buffer。若讀取失敗，應捨棄部分結果。選填欄位請用 `decode_table`。
- `FlatI64` 支援單一帶符號 INT64 欄位。`values` 只存非空值，選填欄位用 `definitions` 的 i16 表示每列是空值 (0) 或有值 (1)。`batch.read(file)` 重用兩個 buffer。`batch.write(&mut out, group_rows, page_rows, encoding, codec)` 重用輸出，寫入 V1 PLAIN 或字典頁，可選 Snappy，不含欄值統計、索引及頁面 CRC。新增鍵會超過 65,536 個鍵或碰撞次數上限時，先前的完整字典頁仍保留，從當頁起到欄塊結束使用 PLAIN。若之前的完整頁面沒有非空值，或整個欄塊都是空值，則省略字典。V1 必填 PLAIN 欄位若取樣顯示重複率低，Snappy 會直接寫入 literal，可能錯過可壓縮的片段。讀寫失敗時應捨棄部分結果。
- `FlatI64` 的 `write_v2` 沿用 `write` 的參數，支援 `Plain`、`Dictionary`、`Delta` 和 `ByteStreamSplit`。字典頁及資料頁預設都有 CRC32，可用 `write_v2_without_crc` 省略。兩者都省略欄值統計與頁面索引。定義層級保持未壓縮，每個資料頁只在壓縮後變小時才存壓縮值。非字典編碼的頁面會先取樣編碼後的位元組，可能錯過 Snappy 壓縮機會。[測試](conformance/test_flat.py) 對照 PyArrow 和 arrow-rs，LZO 和舊式 LZ4 僅驗證自家讀寫。
- `FlatI64::write_v2_indexed(&mut out, group_rows, page_rows, encoding, codec, crc)` 另寫入欄塊統計、層級直方圖、ColumnIndex 和 OffsetIndex。多欄可用 `write_flat_i64_v2_indexed`，在參數最前面加上 `&columns`。每個欄塊各自建立字典，逐頁計算帶符號上下界，全空值頁省略上下界。最後一個參數控制資料頁與字典頁的 CRC32。
- `ListI64` 支援帶符號 INT64 清單。讀取時接受必填或選填的三層 LIST，以及舊式兩層 LIST 與直接 repeated 的整數欄位。舊式 repeated 群組若名為 `array` 或 `<父欄名>_tuple`，會視為結構元素並拒絕。寫入時統一使用三層 LIST，清單和元素都可為 null。`batch.read(file)` 重用三個向量。i16 重複層級 0 開始新列，1 延續同一列。i16 定義層級 0 到 3 依序代表 null 清單、空清單、null 元素及有值元素。例如 `[null, [], [null, 7]]` 對應 `repetitions = [0, 0, 0, 1]`、`definitions = [0, 1, 2, 3]` 及 `values = [7]`。`batch.write(&mut out, group_rows, page_rows, codec)` 依完整列分頁，寫入 V1 PLAIN。失敗時應捨棄部分結果。
- `ListI64` 的 `write_encoded(&mut out, group_rows, page_rows, encoding, codec)` 寫 V1，`write_v2` 使用相同參數寫 V2。兩者支援 `Plain`、`Dictionary`、`Delta` 和 `ByteStreamSplit`。字典按 row group 建立，回退條件同 `FlatI64`，清單內的鍵觸及上限時整頁改用 PLAIN。V1 壓縮整頁，Snappy 碰到高變異的 PLAIN 值時可能只對層級串流找重複片段。V2 保留未壓縮的層級串流，只在值縮小時壓縮值，資料頁和字典頁都有 CRC32。需要省略校驗碼時可用 `write_v2_without_crc`，參數相同。INT64 Delta 寫入時，每個區塊存 256 個差值，分為 4 個小區塊。[LIST 測試](conformance/test_list.py) 對照 PyArrow 和 arrow-rs，LZO 與舊式 LZ4 的清單僅驗證自家讀寫。
- `ListI64::write_v2_indexed(&mut out, group_rows, page_rows, encoding, codec, crc)` 另外寫出頁面索引與欄塊統計。最後的布林值控制資料頁與字典頁的 CRC32。每頁和每個欄塊都有帶符號 INT64 上下界、空值數、重複與定義層級直方圖。全空值頁的上下界為空。OffsetIndex 依頂層列編號，略過字典頁。所有索引集中在資料之後。`scan_range` 可用索引略過頁面，`ListI64::read` 則直接讀完整欄。
- `FlatI64` 與 `ListI64` 都提供 `write_v2_with_bloom`，參數為索引寫入的參數再加上 `bloom_bytes`。多欄版本為 `write_flat_i64_v2_with_bloom`。每欄塊的位元陣列大小須為 32 位元組的倍數，上限 128 MiB。傳 0 時僅保留索引。所有非空值都會納入，包含字典回退後的值。等值查詢可用 filter 略過整個群組。[互通測試](conformance/test_compact_index.py)涵蓋 DuckDB 和 arrow-rs。
- `FlatI64` 與 `ListI64` 會在每個欄塊寫入 `ColumnMetaData.encoding_stats`。例如 V2 欄塊可以有 1 個 PLAIN 字典頁、12 個 RLE_DICTIONARY 資料頁與 4 個 PLAIN 資料頁。判斷資料頁是否全用字典時，要同時看頁面類型與編碼。`ColumnInfo.encoding_stats` 提供寫入端記錄的數量，舊檔可能省略此欄位。
- `read_flat_i64(file, &mut columns)` 和 `write_flat_i64(&columns, &mut out, group_rows, page_rows, encoding, codec)` 支援多個 `FlatI64` 欄位，必填與選填可混用。寫入 V2 可用相同參數呼叫 `write_flat_i64_v2` 或 `write_flat_i64_v2_without_crc`。欄名不得重複，列數須相同。讀取按欄位位置重用 buffer，字典以 column chunk 為單位。
- `table.validate_logical_values()` 會驗證窄整數範圍、一天內的時間、DECIMAL 精度、STRING／ENUM／JSON 的 UTF-8、最多 128 層的 JSON 語法，以及 UNKNOWN 是否全空。可用 `bazel-bin/cli/pqrt validate-values file.parquet` 檢查檔案。一般實體欄位寫入也會執行這些檢查。二進位 DECIMAL 若無法從位元組數判定，精確驗證上限為 4,096 位十進位數。[邊界案例](conformance/test_logical.py)
- `table.variants(&["event"])` 按路徑重組單一 Variant 欄位，支援基本型別、巢狀陣列和部分拆欄的物件。祖先群組不可為 repeated。每列借用 metadata 並持有重組後的二進位值。Parquet 空群組回傳 `None`，Variant null 編碼為 `[0]`，不存在的物件欄位會省略。
- `table.variant_entries(path)` 支援 repeated 祖先，保留到 Variant 群組為止的重複與定義層級，包含 null 及空清單的占位。請給完整路徑，例如 `&["events", "list", "element"]`。相容模式用 `table.variant_entries_compatible(path)`。寫入 1 至 15 層選填 LIST 包住選填 Variant 時，用 `encode_variant_lists("events", depth, &entries)` 推斷拆欄並驗證層級。讀取 MAP value 時，結果不含對應的鍵。
- `table.variants_compatible(path)` 額外容許省略 value 欄位或使用選填欄位群組。若剩餘物件和拆欄鍵名衝突，以拆欄結果為準，包含缺值。兩種模式都拒絕衝突的純量及陣列。[Apache 參考測試](conformance/test_shredding.py) 涵蓋 124 個正常檔、7 個相容模式案例及 6 個預期錯誤。
- `variant_fields(metadata, value)` 按鍵名排序，借用物件各欄的名稱和編碼值。`encode_variants("event", &rows)` 寫入單一未拆欄、未壓縮的 VARIANT(1)。可用 `bazel-bin/cli/pqrt unshred input.parquet output.parquet event` 單獨匯出該欄。
- `encode_shredded_variants("event", &rows)` 依各路徑第一個可表示的非空值，遞迴推斷純量、陣列或物件。第一個非空物件按鍵名排序選取最多 16 個鍵，其餘鍵、型別不符的值及超過 schema 深度限制的子樹保留二進位表示。輸入順序會影響選型，重組時可能重新編排偏移量或短字串編碼。可用 `bazel-bin/cli/pqrt shred input.parquet output.parquet event` 單獨匯出該欄。[寫入驗證](conformance/test_shred_writer.py)
- `validate_variant_parts(metadata, value)` 驗證未拆欄的 Variant 結構和字典索引，`validate_variant(record)` 接受串接的位元組。這是獨立的檢查，巢狀深度上限為 128。
- `encode_with_index_pages` 按 row group 和欄位順序接收每個 chunk 的原始位元組，寫入未壓縮的 INDEX_PAGE、CRC 和 `ColumnInfo::index_page_offset`。Thrift 未定義這種頁面的內容。ColumnIndex 與 OffsetIndex 是另外兩種結構。
- `encode_table_with_bloom` 可指定每個 column chunk 的 Bloom filter 大小，單位為 byte，必須為 32 的倍數，最多 128 MiB，0 代表停用。用 `ColumnInfo::bloom_filter` 讀取，再用 `might_contain` 查詢不含長度前綴的實體位元組。
- `metadata(&bytes)` 只讀 footer，提供 schema、row group、排序鍵、原始統計、自訂鍵值、編碼計數、層級直方圖、地理座標範圍及索引位置。缺少的計數保持空缺，未核對統計和排序宣告是否符合實際資料。
- `decode_physical_compatible(&bytes)` 明確選用相容模式，回傳表格與 `Repairs`。若葉節點沒有舊版標籤或 decimal 資訊，可移除末尾不相容的邏輯註記，並捨棄排序提示。檔案列數為零時，可改用各 row group 的列數總和，仍會核對頁面。FLBA12 時間測資逐值比對完整的 12 個位元組，沒有做日期轉換。
- `decode_physical(&bytes)` 支援八種實體型別和巢狀欄位。用 `rows()` 取得列數，`columns()` 取得各葉節點的路徑、型別、定義和重複層級、非空值。層級上限為零時對應向量為空。BOOLEAN 在記憶體內每值一個 byte，其餘用 PLAIN，BYTE_ARRAY 保留長度前綴。
- `read_physical_into(&file, &mut slot)` 的 `slot` 是初值為 `None` 的 `Option<PhysicalTable>`。每次讀取都重新解析 schema，依欄位位置重用值與層級的 buffer，失敗時清空 slot。`table.write_v2(&mut out, options)` 重用輸出，非空表寫一個群組，略去統計、索引及自訂鍵值。可用 `table.write_v2_pages(&mut out, options, page_rows)` 設定每頁列數上限。
- `encode_physical(&table)` 重寫已解碼的資料和原始 schema。非空表只寫一個 row group、每欄一個 V1 頁面，略去自訂 key-value metadata、統計和索引。`encode_physical_as(&table, encoding)` 可指定 PLAIN、字典、Delta、BYTE_STREAM_SPLIT 或 ALP，不適用的欄位會使用 PLAIN。葉節點的 `annotations` 提供沿途各欄的 logical type 註記和 field ID，會檢查常見註記和實體型別的相容性。實體重寫保留已知 column order 和單一 row group 的排序鍵。合併多個 row group 時會移除局部排序鍵。FILE 群組會檢查欄名、型別和可空性，不會開啟外部檔案。尚未轉換邏輯值或重建 shredded Variant 物件。
- 讀取支援 metadata version 1 / 2、V1 / V2、CRC32、PLAIN、字典、hybrid levels、Delta 整數與位元組陣列、byte stream split、ALP、Snappy、LZ4_RAW、舊版 LZ4、原始 LZO1X、Brotli、GZIP 和無外部字典的 ZSTD。讀取器要求遞增的 Thrift field id、檔內按 schema 順序排列且不重疊的 chunks。解壓後每頁預設上限 512 MiB，schema 深度上限 32。尚缺通用查詢與完整格式驗證。僅用於可信測試資料。
- [plain.rt](parquet/src/plain.rt) 用原生 Rattle 處理 PLAIN 整數，`page_size` 有 AnTT 合約，驗證正值與 signed i32 大小上限。[bounds.rt](parquet/src/bounds.rt) 驗證版本判斷與範圍檢查。其餘模組使用 Rattle 的 `dialect(Rust)`，保留執行期邊界與溢位檢查。Bazel 啟用 Rattle 證明檢查，測試涵蓋所列子集，尚無完整 Parquet 語意的端到端形式化證明。

新檔案建議使用 `Compression::Lz4Raw`，指定 `Compression::LegacyLz4` 可輸出舊版 Hadoop 格式。相容性測試可指定 `Encoding::LegacyDictionary` 或 `Encoding::LegacyLevels`。新版檔案建議使用標準字典和 hybrid levels。舊版 BIT_PACKED 巢狀測資與 parquet-java 比對一致，PyArrow 23 解出的值有差異。

## 選擇性讀取與摘要

範圍查詢使用從零起算的葉節點編號，範圍包含兩端。每個命中值依儲存順序回傳原始列號和值，列號從零開始。同一列可以命中多次。例如在 `[null, [], [7, null, 7], [7]]` 搜尋 7，回傳列號 `[2, 2, 3]`。空值和空清單都不會命中。結果不重建清單的偏移量或 MAP 鍵值配對。

[重複欄位測試](conformance/test_scan_repeated.py) 涵蓋多層 LIST 與 MAP。帶 OffsetIndex 的頁面和 V2 頁面必須從新列開始，無索引的 V1 頁面可延續前一列。有層級直方圖時，查詢會核對層級位置數與頂層列數。選定欄位上限為 67,108,864 個位置，包含空值與空容器。

| API | 支援欄位 | 界限與結果 |
|---|---|---|
| `scan_bool_range` | BOOLEAN | `bool`，false 排在 true 之前 |
| `scan_range` | 帶符號 INT32、INT64，含較窄的帶符號註記 | `i64` |
| `scan_unsigned_range` | UINT8、UINT16、UINT32、UINT64，支援新舊註記 | `u64` |
| `scan_int96_range` | 舊式 INT96 時間戳記 | `(i32, i64)`，帶符號的 Julian day 與奈秒，不轉換時間原點 |
| `scan_temporal_range` | DATE、TIME、TIMESTAMP | `i64`，DATE 使用天數，其餘依原始時間單位，不轉換時區 |
| `scan_unscaled_range` | 以 INT32 或 INT64 儲存的 DECIMAL | 未縮放的 `i64`，例如小數位數為 2 時，123 代表 1.23 |
| `scan_binary_range` | 使用位元組或 DECIMAL 排序的 BYTE_ARRAY、FIXED_LEN_BYTE_ARRAY | 以不含長度前綴的 `&[u8]` 指定界限，每筆命中回傳原始 `Vec<u8>` |
| `scan_float_range` | FLOAT16、FLOAT、DOUBLE | 界限與結果為 `f64`，正負零相等，NaN 不命中 |
| `scan_nan` | FLOAT16、FLOAT、DOUBLE | 不需界限，回傳 `u64`，低 16、32 或 64 位保留 NaN 原始位元 |

使用 `scan_range_into` 或 `scan_unsigned_range_into` 時，最後一個參數傳入可變的 `Matches` 或 `Matches<u64>`，即可重用兩個輸出向量。發生錯誤時會清空結果與計數。

二進位 DECIMAL 使用大端序二補數，依原始小數位數表示。例如小數位數為 2 時，`&[0xff, 0x83]` 與 `&[0x83]` 都代表 −1.25。未註記的二進位值、STRING、ENUM、JSON、BSON 和 UUID 按無號位元組順序比較。

INT96 只在宣告 INT96_TIMESTAMP_ORDER 時使用頁面界限篩選。其他支援的型別使用 TYPE_ORDER，浮點欄位也支援 IEEE_754_TOTAL_ORDER。數值查詢忽略舊格式的 NaN 界限，NaN 查詢依計數跳頁。整數與按位元組比較的等值查詢會檢查 Bloom filter。二進位 DECIMAL 與浮點數可能有多個等價的位元表示，因此略過單一鍵的 Bloom 查詢。詳見[實體欄位查詢測試](conformance/test_scan_physical.py)。沒有索引時逐頁讀取。結果中的 `decoded_pages`、`skipped_pages`、`bloom_skipped_groups` 分別統計解碼頁數、依索引跳過的頁數、依 Bloom filter 跳過的群組數。

只適用於可信的 metadata。錯誤的索引或 Bloom filter 可能漏掉結果，跳過的頁面不檢查 CRC。[測試](conformance/test_scan.py) 涵蓋損毀頁面和 Bloom 誤判。

- `ColumnInfo::page_headers(file)` 讀取頁首、統計及字典排序旗標，不解壓或驗證頁面內容。`ColumnInfo::page_index(file, leaf, group.rows)` 讀取頁面位置、界限、計數和直方圖。須傳入同一份檔案和對應的葉節點。
- `summarize_files(&[("a.parquet", &a), ("b.parquet", &b)])` 可合併 schema 位元組及欄位順序相同的 PAR1 檔案摘要，略去檔案層級的自訂屬性。`summary_groups(file)` 讀取 `_metadata` 每組的相對路徑和列數。每個群組須來自同一個檔案。兩者都不會開啟路徑。[測試](conformance/test_summary.py) 和 PyArrow 雙向交換摘要。

## FILE 參照

在已解碼的實體表格使用 `table.file_references(&["attachments", "list", "element"])`，以完整 schema 路徑選取 FILE 群組。`FileEntry` 保留重複及父層定義層級，可區分空清單、缺少的群組與零長度資料。字串為空時視為未設定。若非空引用違反來源或範圍規則，整次選取會回傳錯誤。

`reference.resolve(None)` 會使用 inline 資料。外部物件則由呼叫端提供 `Some((uri, bytes))`，包含原始 URI 和整份物件內容。兩者都有時優先使用 inline，否則會核對 URI 及位元組範圍。函式庫不會連線、解析 MIME 或驗證 checksum。[測試與範例](conformance/test_file_reference.py)

## 保留 row group 的重寫

以下 API 接受可信的未加密檔案，保留群組邊界、鍵值、排序資訊及支援的欄位統計。預設每組每欄寫一個資料頁，可指定列數上限。寫入時重建位置，略去舊 Bloom filter 和未知的 footer 欄位。來源統計可能缺漏，重寫時不會全面重新驗證。

| API | 資料頁 | 統計與索引 |
|---|---|---|
| `rewrite_with_properties(file, encoding)` | V1，可選編碼 | 頁首統計，無索引 |
| `rewrite_v2(file)` | 未壓縮 PLAIN V2 | 頁首統計，重算浮點 NaN 數量 |
| `rewrite_v2_indexed(file)` | 未壓縮 PLAIN V2 | 非空群組重建 OffsetIndex，包含 BYTE_ARRAY 資料長度。依欄位宣告的排序規則重建符合條件的 ColumnIndex。 |
| `rewrite_v2_as(file, options, indexed)` | V2，可選編碼、壓縮及 CRC32 | `indexed` 為真時重建頁面索引，否則寫入頁首統計。 |
| `rewrite_v2_pages(file, options, page_rows, indexed)` | V2，每頁最多 `page_rows` 個頂層列 | 啟用索引時，依欄位排序規則重建位置和上下界。 |

每頁列數必須大於零。長清單仍保留在同一頁。每個欄塊最多共用一個字典，Delta 前綴、字典索引的位元封裝及位元組分流從每頁重新開始。多頁欄塊保留欄塊統計，略去頁首統計。啟用索引時，每頁記錄起始列、位置及含頁首的儲存長度。BYTE_ARRAY 另記錄不含長度前綴的原始資料大小。

若多頁欄塊採用 TYPE_ORDER，寫入器會依每頁實際值與空值重算下列型別的 ColumnIndex。

- 整數依宣告的帶符號或無符號順序比較，支援重複欄位。DATE、TIME 與 TIMESTAMP 採帶符號比較。
- DECIMAL 以未縮放的帶符號整數比較。INT32 和 INT64 採小端序，定長與變長二進位採大端序二補數，可直接比較帶符號延伸的高精度值。
- BOOLEAN 和按無符號位元組排序的二進位資料（含字串與 UUID）也支援重複欄位。空字串和整頁空值有不同標記。
- FLOAT16、FLOAT 和 DOUBLE 逐頁計算 NaN 數量。上下界排除 NaN，下界為零時寫入 −0，上界為零時寫入 +0。只要有一頁的非空值全是 NaN，整個欄塊就省略 ColumnIndex。

採用 IEEE_754_TOTAL_ORDER 時，V2 重寫會依原始位元重算浮點欄塊與頁面上下界。保留正負零，只有非空值全是 NaN 時才使用按全序排列的 NaN 上下界。INT96_TIMESTAMP_ORDER 先比較帶符號的儒略日，再比較帶符號的奈秒數。INT96 採用 TYPE_ORDER 時省略 ColumnIndex。

重寫保留來源的欄位排序規則。缺少排序或尚未支援時，只寫 OffsetIndex。單頁 TYPE_ORDER 欄塊若有非空值，仍依賴可信的來源上下界。

`PhysicalV2::default()` 使用未壓縮 PLAIN，字典頁和資料頁都有 CRC32。原本的 `rewrite_v2` 和 `rewrite_v2_indexed` 保持省略 CRC。可選 `Plain`、`Dictionary`、`Delta`、`DeltaLength`、`ByteStreamSplit` 或 `Alp`，不適用時回退為 PLAIN，舊編碼僅供 V1。字典頁一律套用欄塊指定的壓縮格式。V2 保留未壓縮層級，資料頁只在值縮小時使用壓縮。Snappy 對固定寬度數值的 PLAIN 或分流資料取樣。寫入 PLAIN 或 DELTA_LENGTH_BYTE_ARRAY 時會嘗試匹配共用前綴，16 位元組的 PLAIN 資料另會偵測常見的重複值。其餘固定長度二進位的 PLAIN 或分流資料若達 64 KiB，會在開頭、中間與結尾各試壓 8 KiB。任一處變小就完整搜尋。大型 PLAIN BYTE_ARRAY 頁面若前 16 KiB 壓縮效果有限，短值會嘗試複製重複的長度前綴。取樣可能錯過壓縮機會。

執行 `bazel-bin/cli/pqrt physical-indexed input.parquet output.parquet dict snappy` 可寫出有索引的 V2，改用 `physical-v2` 則保留頁首統計。兩者指定編碼與壓縮格式時都會啟用 CRC。可再附上每頁列數上限，例如 `dict snappy 8192`。[測試](conformance/test_physical_v2.py) 涵蓋八種實體型別。ALP 另用獨立解碼器檢查，LZO 和舊式 LZ4 的值僅驗證自家讀寫。

## 模組化加密

[`crypto`](parquet/src/crypto.rt) 提供 `decrypt_footer`、`decrypt`、`decode_encrypted` 和 `encrypt`。指定 AES_GCM_V1 或 AES_GCM_CTR_V1 與預期的 AAD 前綴。寫入時可選整檔共用金鑰、分欄金鑰或公開欄位。若使用明文簽章頁尾，每欄都要明確指定公開或分欄金鑰。加密轉寫保留 schema、row group、編碼、壓縮方式與欄位順序註記，略去頁尾統計、排序鍵和自訂 metadata。

[索引與 Bloom filter 測試](conformance/test_crypto_aux.py)涵蓋 parquet-java 雙向互通。轉寫會重算頁面位址和大小，保留支援的 split-block filter。加密欄位在兩種模式下都用 GCM 保護 ColumnIndex、OffsetIndex、Bloom 標頭與位元陣列。有 ColumnIndex 時必須附 OffsetIndex。公開欄位的索引與 filter 也公開。查詢前需用 `decrypt` 在記憶體還原整份 PAR1 明文，請妥善保護這些資料。

呼叫端提供可信的 `Provider`，負責金鑰授權、產生檔案識別碼與 nonce、驗證 GCM 標籤和限制跨檔案金鑰使用次數。CTR 的資料頁內容及公開欄位沒有密碼學完整性保證。明文簽章頁尾會公開 metadata。[測試介面](conformance/test_crypto.py) 透過管線使用 Python cryptography，只供互通性測試。函式庫沒有內建 AES 或正式環境金鑰管理。

14 個 Apache 加密檔都已和 parquet-java 逐值比對。V1 寫入由 parquet-java 驗證。巢狀 V2 將整頁內容連同 levels 加密，已通過 PyArrow 23 雙向驗證。parquet-java 1.18.2 無法驗證這個 V2 測資，搭配該版本請使用 V1。

## 使用

在 Bazel 的 Rattle target 加上 `//parquet` 和 `@rattle//library/std` 依賴。API 都回傳 `Result<_, &'static str>`。整數 API 每個欄位用 `Vec<i64>` 擁有資料，欄名須非空且唯一，所有欄長度一致。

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

讀取 nullable 資料請用 `decode_table(&bytes)`。回傳的 `(cols, fields)` 按欄位位置配對，`fields[i].width` 為原始寬度（4 或 8 bytes）。若 `fields[i].optional` 為真，請檢查 `fields[i].valid[row]`，null 位置的 0 只是占位值。讀取表格上限是 67,108,864 個儲存格。`decode` 與 `decode_into` 遇到實際的 null 會回傳錯誤。

整數資料也能用 `decode_batches` 和 `encode_segments` 在 row group 邊界分段。讀取每欄、寫入每段原始資料以 4 MiB 為目標，所有結果仍完整保留在記憶體中。串接輸出後與原本的 `encode` 逐位元組相同。

需要重用記憶體時可用 `encode_into(&cols, group_rows, page_rows, &mut bytes)` 和 `decode_into(&bytes, &mut cols)`。結果寫入原來的 `Vec`，讀取時依欄位位置重用配置。若操作失敗，輸出可能不完整，請丟棄其內容。

## 大型連續 buffer

`encode` 與 `decode` 預設一次預留容量。使用 `encode_with_reservation(&cols, group_rows, page_rows, Reservation::Grow)` 或 `decode_with_reservation(&bytes, Reservation::Grow)` 可選擇分階段配置。新 buffer 的容量需求達 16 MiB 時，先配置較小區塊再擴充。固定版本的 Rattle 在 Linux 上可能因此減少缺頁，但無法保證取得大頁面或穩定延遲。

可重用 buffer 時建議優先重用。記憶體碎片較多時，初步試驗曾有一次 64 MiB 讀取耗時約 597 ms。[獨立診斷](reports/growth.md) 記錄另一輪的最慢樣本及整個程序的缺頁次數。[配置器比較](reports/allocators.md) 對兩種策略分開驗收。

## 完整測試

可信的大型檔案可用 `decode_physical_with_limits` 指定頁面和字典展開上限。完整測試需要數 GiB 可用記憶體來檢查 Apache 大型 MAP。LZO 的交叉驗證需要系統提供 `liblzo2.so.2`。

整數與實體欄位兩條路徑各自掃描 261 份 Apache 檔案。[相容性報告](reports/compatibility.md) 分開列出已比對值、只完成重寫及讀取失敗的案例。

本機使用 Python 3.12、JDK 21、Rust、Bazel 9.3.1 及已建置的 Rattle。官方測資和 Java 依賴會下載到 `.cache/`。

```sh
python3 -m venv .venv
.venv/bin/pip install -r conformance/requirements.txt
./check.sh
```

原生檢查執行 Rattle 的 Bazel 檢查、單元測試、跨實作測試並核對已提交的報告。變更支援範圍時可用 `./check.sh --update` 重建報告，逐項審查差異。GitHub Actions 用 rustc 與 LLVM 測量相同函式本體的行覆蓋率，門檻 95%。該流程會移除合約，無法驗證 Rattle 證明。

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

[配置器比較](reports/allocators.md) 涵蓋四種條件和五種資料規模。依照[重跑步驟](perf/README.md)使用 `--strict`，任何一組讀取或寫入的中位數未領先就會失敗。這份比較限未壓縮的必填 INT64。

固定 8 MiB、2 至 128 欄的必填 INT64 測試中，[每欄獨立配置](reports/widths.md) 有 28/32 組領先。調整 glibc 後，32 及 128 欄的新配置讀取仍落後。兩邊都用[單一連續向量](reports/matrix.md) 讀取時，三輪均為 32/32 組領先。兩次使用同一套寫入 API。這些本機測量未涵蓋巢狀欄位和 Variant。

[UINT64 索引查詢](reports/uint-scan.md)與[重測](reports/uint-scan-repeat.md)使用相同的 PyArrow 檔案，逐筆比對列號和值。在高負載共用主機上，四種配置合併三輪樣本後，兩次都在 96/96 組領先 arrow-rs 低階 API，通過[嚴格驗收](perf/README.md#indexed-uint64-scans)。倍率中位數為 1.543 倍與 1.561 倍，各有 95 組每輪都領先。這組計時限單一必填 UINT64 欄位的讀取。

[可空 UINT64 清單的索引查詢](reports/list-scan.md)與[重測](reports/list-scan-repeat.md)在高負載共用主機上合併三輪樣本後，兩次都是 96/96 組領先 arrow-rs 低階 API，通過[嚴格驗收](perf/README.md#indexed-list-of-uint64-scans)。倍率中位數為 1.615 倍與 1.620 倍，分別有 95 組與 94 組每輪都領先。此處只計時條件查詢讀取，同一列的多次命中會逐筆比對。

[混合二進位測試](reports/binary-mixed.md)與[重測](reports/binary-mixed-repeat.md)在高負載共用主機上使用偏態分布和共用前綴資料，涵蓋四種[緩衝區與配置器設定](perf/README.md#mixed-binary-distributions)。合併三輪樣本後，兩次均有 128/128 組領先 arrow-rs 低階 API。讀取倍率中位數為 5.51 倍與 5.84 倍，寫入為 3.34 倍與 3.52 倍。首次測量有兩組各落後一輪。雙方讀取時各自回傳原生格式，寫入的 16 個檔案中有 3 個比 arrow-rs 大，最多增加 3.26%。

[可空二進位欄位比較](reports/binary.md) 與[重測](reports/binary-repeat.md) 使用 BYTE_ARRAY 與 16 位元組的 FIXED_LEN_BYTE_ARRAY，每個檔案含 8 個 V2 頁面。高負載共用主機上，兩次測量各有 128 組比較，三輪合併後全數領先 arrow-rs 低階 API。兩次讀取倍率中位數為 5.59 倍與 5.40 倍，寫入為 3.67 倍與 3.97 倍。分開看各輪，有一組在其中一輪落後，為 0.959 倍。[測量方法](perf/README.md#nullable-binary-columns) 說明原生結果格式、配置器對照和 Snappy 壓縮決策。

[可空 FLOAT 與 DOUBLE 比較](reports/nullable-floats.md) 使用單一選填欄位、32 個 V2 頁面及 20% 空值機率。雙方均關閉 CRC。高負載共用主機上，四種配置共 128 組比較，三輪合併後全數領先 arrow-rs 低階 API，127 組每輪都領先。讀取與寫入各 64 組的倍率中位數分別為 1.91 倍與 13.21 倍。僅調校 glibc 時，未壓縮的週期 DOUBLE 分流讀取最接近平手，合併後為 1.003 倍。[測量方法](perf/README.md#nullable-float-and-double) 說明記憶體中的層級格式、重用輸出、配置器調校與 Snappy 壓縮決策。

[FLOAT 與 DOUBLE 實體欄位比較](reports/floats.md) 測試單一必填欄位、一個 V2 資料頁、PLAIN 與 BYTE_STREAM_SPLIT，搭配無壓縮及 Snappy。雙方均關閉 CRC。高負載共用主機上，四種配置共 128 組比較，三輪均領先 arrow-rs 低階 API。讀取、寫入各 64 組的倍率中位數為 1.56 倍和 3.28 倍。[測量方法與初版數據](perf/README.md#physical-float-and-double) 說明位元比對、實際壓縮狀態與配置方式。

[單欄 INT64 比較](reports/flat.md) 另測可空值、字典及 Snappy。四種條件都對照 arrow-rs 低階 API，報告列出各組讀寫倍率、三輪皆領先的組數及壓縮檔案大小。

[含索引的平面 INT64 比較](reports/flat-indexed.md)與[重測](reports/flat-indexed-repeat.md)涵蓋必填單欄、可空單欄與 8 欄混合檔案。完整讀取與含索引寫入跨四種[緩衝區及配置器設定](perf/README.md#indexed-compact-int64)，兩次合併三輪樣本後都在 192/192 組領先 arrow-rs 低階 API。讀取倍率中位數為 1.959 倍與 1.964 倍，寫入為 3.950 倍與 4.355 倍。首次有兩組各落後一輪，重測每輪都領先。24 個檔案中有 6 個多出 153 位元組。雙方的選填 metadata 和 Snappy 壓縮決策有差異，計時時都關閉 CRC 與 Bloom filter。

[平面 INT64 V2 比較](reports/flat-v2.md) 測試必填與可空欄位、四種編碼、無壓縮與 Snappy，共 32 種輸入。雙方寫入均關閉 CRC。在高負載共用主機上，合併三輪樣本後，讀寫各 128 組都領先 arrow-rs 低階 API，倍率中位數分別為 1.84 倍與 2.91 倍。只有重用緩衝區、以未壓縮 BYTE_STREAM_SPLIT 寫入必填隨機值時落後一輪。[各配置結果](perf/README.md#compact-int64-with-v2-data-pages) 列出壓縮取捨與前次量測。

[字典回退比較](reports/flat-fallback.md) 使用平面 INT64，每個欄塊包含 512 KiB 字典、12 個字典編碼的 V1 資料頁與 4 個 PLAIN 資料頁。雙方讀取相同的 arrow-rs 檔案。在高負載共用主機的四組配置下，三輪合併後 64 組都領先，62 組每輪都領先。讀寫各 32 組的合併中位數比值再取中位數，讀取為 1.46 倍，寫入為 3.38 倍。未壓縮的可空隨機資料在重用緩衝區與只調校 glibc 時，讀取各落後一輪。八個檔案都略小（0.02–0.18%）。[最初量測](https://github.com/relationalproof/parquet-rt/blob/e78f7b810b4f6447a05ad5a266f010273c96faa8/reports/flat-fallback.md)的 32 組讀取在合併後全部落後。

[LIST 字典回退比較](reports/list-fallback.md) 每檔有兩個 row group，每組 16 個資料頁，雙方都從第 13 頁改用 PLAIN。24 種輸入涵蓋三種清單長度分布、連號與隨機鍵、V1 與 V2、無壓縮與 Snappy。在高負載共用主機上，三輪合併後 192 組都領先 arrow-rs 低階 API，189 組每輪都領先。讀寫各 96 組的合併中位數比值再取中位數，讀取為 1.85 倍，寫入為 2.24 倍。短清單有兩組 V1 Snappy 寫入與一組未壓縮 V2 讀取在第三輪落後。24 個檔案都較小，差距為 0.05–2.29%。V2 Snappy 的 192 個資料頁中，parquet-rt 壓縮了 78 頁，arrow-rs 壓縮了全部 192 頁。雙方讀取同一份 arrow-rs 檔案，寫入時都關閉欄值統計、頁面索引與 CRC。

[多欄可空 INT64 比較](reports/nullable.md) 固定 262,144 個位置，每格空值機率 20%，欄數從 2 到 128。兩個 reader 都輸出非空值與 i16 定義層級。這台機器上，PLAIN 與字典加 Snappy 的 64 組讀寫比較在三輪中都領先 arrow-rs 低階 API。此測試的頁面和資料量都比必填 INT64 的多欄比較小。

[可空 LIST 比較](reports/lists.md) 涵蓋三種長度分布、null 清單、空清單與可空 INT64 元素。這台機器上，24 組比較在三輪中都領先 arrow-rs 低階 API。合併中位數比值為讀取 1.52–2.47 倍、寫入 3.46–6.80 倍。每個 row group 只有一個未壓縮 V1 PLAIN 頁面，未量測 Variant 重組。

[LIST 編碼與壓縮比較](reports/list-codecs.md) 重測 PLAIN 並加入字典編碼，兩者都測無壓縮和 Snappy。三輪都在 96 組比較中領先。將讀寫各 48 組的合併中位數比值再取中位數，讀取為 1.70 倍，寫入為 3.24 倍。最長清單的兩種未壓縮檔案都比 arrow-rs 大。測試在共用主機上固定單一 CPU，個別時間會隨負載波動。每個 row group 使用一個 V1 資料頁，未量測 V2、Delta 和 ByteStreamSplit。

[含索引 V2 LIST 比較](reports/list-indexed.md)與[重測](reports/list-indexed-repeat.md)涵蓋完整欄位讀寫，每檔 32 個資料頁。四種[緩衝區與配置器設定](perf/README.md#indexed-v2-list-of-int64)合併三輪樣本後，兩次均有 128/128 組領先 arrow-rs 低階 API。讀取倍率中位數為 2.100 倍與 2.123 倍，寫入為 1.838 倍與 1.877 倍。首次有 3 組寫入各落後一輪，重測有 1 組。雙方都寫索引與欄塊統計，Snappy 實際壓縮頁數有差異。完整讀取略過索引。

[V2 LIST 比較](reports/list-v2.md) 涵蓋 PLAIN、字典、ByteStreamSplit、兩種 Delta 輸入、三種長度分布，以及四組緩衝區和配置器設定。在負載偏高的共用主機上，三輪各 120 組比較都領先 arrow-rs 低階 API。讀寫各 60 組的合併中位數比值再取中位數，讀取為 1.866 倍，寫入為 3.907 倍。雙方每個 row group 都只寫一個未壓縮資料頁，並關閉 CRC。預設的 `write_v2` 仍寫入 CRC。

[V2 Snappy 比較](reports/list-v2-snappy.md) 涵蓋 27 種輸入，沿用上述四組緩衝區和配置器設定。三輪各 216 組都領先。讀寫各 108 組，合併三輪樣本後，倍率中位數分別為 1.982 倍與 2.901 倍。

兩組 LIST 測試共 42 個輸出檔都比 arrow-rs 的對應檔案小。與先前的 parquet-rt 量測相比，檔案最多增加 1.29%。[各配置結果](perf/README.md#snappy-v2-list-value-encodings) 含前次量測連結。這兩組測試使用緊密排列的值與層級緩衝區，計時範圍為完整 LIST 讀寫。

V2 的層級資料不壓縮。啟用 Snappy 後，108 個資料頁中 parquet-rt 壓縮了 70 頁，arrow-rs 壓縮了全部 108 頁。雙方讀取相同的 arrow-rs 檔案。單看兩邊所有資料頁都壓縮的 12 種週期輸入，共 96 組比較，讀取速度比中位數為 2.039 倍，寫入為 3.626 倍。雙方都關閉 CRC、統計資訊與索引。

## 測試與計時方式

[bench.py](bench.py) 用固定種子產生資料，包含 i64 兩端、0、±1 和隨機位元。每組資料經過三個 writer 與三個 reader 的九種配對，逐位元組比較解碼結果。[arrow-rs 程式](arrow/src/main.rs) 另外檢查欄名、型別、必填層級、row group 和每個 data page 的實際筆數、編碼、壓縮及統計資訊設定。`--check-only` 跑四組邊界案例，完整 benchmark 再跑五組效能案例。

- **Rattle** 使用 O3、whole program。**typed** 使用 arrow-rs 的 `SerializedFileReader`、`SerializedFileWriter`、`Int64Type`，同樣產出具體的 i64 向量，是主要對照。**Arrow** 使用 `ParquetRecordBatchReaderBuilder` 與 `ArrowWriter`，讀取 batch 上限為整表列數。兩個 Rust 路徑均為 Cargo release。
- 所有 reader 均讀取同一份 typed writer 產生的檔案。writer 使用相同的原始值、row group 和 page 大小，關閉 dictionary、統計資訊、offset index 及 Arrow schema metadata。輸出預留容量均為原始位元組數加 1/128 和 4096 bytes。各實作的 footer 仍略有不同。
- 計時含讀取 metadata、建立 reader / writer、配置輸出及完整編解碼。排除程序啟動、檔案 I/O、建立輸入欄位和 Rust schema / properties、結果釋放、驗證。預設每次重建輸出，前一份在下一次計時前釋放。使用 `--reuse` 時只比較 Rattle 與 typed，兩邊重用輸出向量，仍每次重新建立 reader / writer。未統一各自的 allocator。
- 單執行緒，三輪輪替執行順序，每輪各自啟動程序，暖身 6 次再量 12 次。表格採 36 筆中位數，吞吐量以未壓縮資料量計。CSV 保留暖身，分析時篩選 `warmup == 0`。小資料會受快取影響，數字不能直接當作磁碟吞吐量。

## 授權

parquet-rt 採用 [Apache License 2.0](LICENSE) 授權。Brotli 字典資料來自 google/brotli，依 [MIT 授權](third_party/brotli/LICENSE)使用。
