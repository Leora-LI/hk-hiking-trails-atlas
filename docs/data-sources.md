# 資料來源與更新紀錄

## 目錄及線形

目錄採用 2026 年 12 月 19 日的 `HK_AFCD_Enjoy_Hiking_Routes_150.xlsx`，沿用 150 個 `route_id` 及對應的漁護署詳情連結。路線名稱、起終點、地區、類型、參考里程、難度和線形來自漁農自然護理署透過空間數據共享平台（CSDI）發布的《郊野公園的遠足徑》。資料權利歸香港特別行政區政府及相關機構所有。 [CSDI 資料集](https://portal.csdi.gov.hk/csdi-webpage/dataset/afcd_rcd_1665568199103_4360) · [CSDI 使用條款](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC)

CSDI 於香港時間 2026 年 12 月 20 日下載時共回傳 168 個要素。150 條目錄路線中，149 條按唯一的官方詳情連結配對。荃錦至石龍拱（`AF-699`）配對至 `oth_53`，核對項目為名稱、新界西區、特色路線、7.1 公里及起終點。配對依據見 [route_matches.csv](../data/route_matches.csv)。 [荃錦至石龍拱官方詳情](https://www.hiking.gov.hk/trail/info/id/Q0RKR25WR2JsUnB5aVVyOFZYeEhGZz09) · [CSDI 原始查詢接口](https://portal.csdi.gov.hk/server/rest/services/common/afcd_rcd_1665568199103_4360/FeatureServer/0)

| 網站欄位 | 整理方式 |
| --- | --- |
| 路線名稱 | CSDI 的 `TRAIL_NAME_TC` 與 `SECTION_NO`。四大長途遠足徑各段獨立收錄。 |
| 路線描述 | 地區、類型、難度及起終點取自 CSDI 欄位。難度採用 CSDI 的文字分級。 |
| 參考里程 | CSDI 的 `MEASURE_LEN` 由米換算成公里。 |
| 線形 | 以 CSDI 的線形發布 WGS84 GeoJSON。座標為經度、緯度，保留原有線段及頂點順序，座標四捨五入至小數點後六位。 |
| 官方詳情 | 連至郊野樂行，供查閱預計用時、評分、路況及 GPX。 |

起終點以 CSDI 提供的地名顯示。線形保留 CSDI 的順序，部分線的儲存方向與路線介紹的方向不同。這次檢查了 150 條路線的配對、座標範圍和線段結構，另在地圖上抽查配對和顯示。路線經過之處及最新通行狀況請查閱漁護署。 [郊野樂行版權告示](https://www.hiking.gov.hk/content/copyright_notice)

## 網頁底圖與程式庫

- 矢量底圖使用 OpenFreeMap Liberty，保留 OpenFreeMap、OpenMapTiles 和 OpenStreetMap 署名。矢量圖未能載入時，使用 OpenStreetMap 標準瓦片。 [OpenFreeMap 接入說明](https://openfreemap.org/quick_start/) · [OpenStreetMap 瓦片使用政策](https://operations.osmfoundation.org/policies/tiles/)
- 航空影像使用地政總署的 WGS84 XYZ Imagery Map API。地政總署標識及資料署名隨航空影像顯示。不同縮放範圍的衛星底圖含 NASA／USGS 資料。 [Imagery Map API](https://tools.csdi.gov.hk/csdi-webpage/apidoc/ImageryMapAPI)
- 網站附有 Leaflet 1.9.4、MapLibre GL JS 5.6.1 和 Leaflet 的 MapLibre 綁定 0.1.4。許可文本與相應的第三方檔案隨站點附上。 [Leaflet](https://leafletjs.com/) · [MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/) · [Leaflet 綁定](https://github.com/maplibre/maplibre-gl-leaflet)

## 更新來源檔

本機 `data/raw/csdi_source.json` 記錄完整的原始查詢網址、下載時間、要素數量和圖層欄位。更新時，保留原始下載檔和取得日期，核對電子表格的路線編號及官方詳情連結，再執行整理腳本。修改 `--catalogue-date` 時應使用目錄實際的快照日期。
