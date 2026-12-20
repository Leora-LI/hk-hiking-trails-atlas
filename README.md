# 香港遠足路線地圖

[開啟互動地圖](https://leora-li.github.io/hk-hiking-trails-atlas/)

地圖收錄 2026 年 12 月 19 日目錄內的 150 條路線。150 條均有香港漁農自然護理署的 CSDI 開放線形。可按名稱、路線編號、地區、類型和難度查找，切換街道地圖或地政總署航空影像，並開啟漁護署的路線詳情。

## 在本機預覽

在倉庫根目錄執行以下命令，然後開啟 [本機預覽](http://localhost:8000/)。

```powershell
python -m http.server 8000 --directory dist
```

## 路線資料

| 檔案 | 內容 |
| --- | --- |
| [dist/data/catalogue.json](dist/data/catalogue.json) | 150 條路線的目錄、官方詳情連結及快照日期。 |
| [dist/trails.geojson](dist/trails.geojson) | 根據目錄配對的 WGS84 線形，可匯入 QGIS 或 ArcGIS Pro。 |
| [data/route_matches.csv](data/route_matches.csv) | 目錄編號與 CSDI 要素編號的配對記錄。 |
| [docs/data-sources.md](docs/data-sources.md) | 資料欄位、配對方法、版權及底圖服務來源。 |

本機的 `data/raw/` 放有原始 Excel、CSDI 下載檔及下載紀錄。更新原始檔後執行下列命令，再核對目錄日期和配對結果。

```powershell
python -B scripts/build_trails.py --catalogue-date 2026-12-19
python -B scripts/validate_trails.py
```

GitHub Pages 採用 GitHub Actions 發布。推送至 `main` 時，工作流程會先驗證目錄、線形和網頁資源，再發布 `dist/`。
