# RealSense D415 錄影工具 / RealSense D415 Recorder

用 Intel RealSense D415 相機錄下 **彩色影像** 和 **對齊到彩色的深度影像**，存成 ROS 2 錄影檔（rosbag）。所有程式都在 Docker 裡面執行，電腦上不用另外安裝 ROS。

Records **color video** and **depth aligned to color** from an Intel RealSense D415 camera into ROS 2 recording files (rosbags). Everything runs inside Docker, so you do not need to install ROS on the computer.

> 需要 **Ubuntu Linux 電腦**（建議 22.04 或 24.04）並在**桌面環境**下使用（不能透過 SSH）。
> Requires an **Ubuntu Linux computer** (22.04 or 24.04 recommended), used **at the desktop** (not over SSH).

---

## 快速流程 / Quick steps

```bash
./build.sh                     # 只需第一次 / first time only
./check_camera.sh              # 確認相機接在 USB 3 / camera is on USB 3
./preview.sh                   # 看畫面、調角度，Ctrl+C 結束 / adjust the angle, Ctrl+C to quit
./record.sh 3F_1215_run03      # 錄影，Ctrl+C 停止 / record, Ctrl+C to stop
./view.sh                      # （另一個終端機）錄影時看畫面 / (second terminal) watch while recording
./bag_info.sh 3F_1215_run03    # 檢查錄好的檔案 / check the recording
./play.sh 3F_1215_run03        # 播放錄好的影片（不用相機）/ play it back (no camera needed)
```

錄影檔存在專案資料夾裡的 / Recordings are saved in the project folder: **`bags/<檔名 name>/`**（例如 / e.g. `~/DL_FNAL/bags/3F_1215_run03/`）。第一次錄影時會自動建立 `bags/` 資料夾。 / The `bags/` folder is created automatically the first time.

---

## 1. 安裝 Docker / Install Docker

**只需要做一次。** 打開「終端機」（Terminal，快捷鍵 `Ctrl+Alt+T`），一行一行貼上並按 Enter。輸入密碼時畫面不會顯示字，是正常的。

**Only once.** Open a **Terminal** (`Ctrl+Alt+T`), paste each line and press Enter. Your password is not shown while you type; that is normal.

```bash
sudo apt update
sudo apt install -y curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

接著 **登出再登入**（或重新開機），讓權限生效。然後測試：

Then **log out and back in** (or restart) so the permission takes effect. Then test:

```bash
docker run --rm hello-world
```

看到 `Hello from Docker!` 就成功了。 / If you see `Hello from Docker!`, it works.

---

## 2. 下載這個專案 / Download this project (clone)

```bash
cd ~
git clone https://github.com/CRAZY0921/door-light-inspection.git DL_FNAL
cd DL_FNAL
```

（`https://github.com/CRAZY0921/door-light-inspection.git` 請換成這個專案的網址。之後每次使用前都要先 `cd ~/DL_FNAL`。）

(Replace `https://github.com/CRAZY0921/door-light-inspection.git` with this project's address. Before each use, run `cd ~/DL_FNAL` first.)

---

## 3. 建立 image / Build the image

```bash
./build.sh
```

第一次會下載約 1–2 GB，需要 5–15 分鐘，需要網路。看到 `[OK] 完成 / Done` 即可。之後不用再做，除非程式有更新。

The first time downloads about 1–2 GB and takes 5–15 minutes (needs internet). Wait for `[OK] 完成 / Done`. No need to repeat unless the project is updated.

---

## 4. 確認相機 / Check the camera

1. 用相機附的 USB 線，插到電腦的 **USB 3 孔**（通常是 **藍色**，或旁邊標 **SS**）。
   Plug the camera's cable into a **USB 3 port** (usually **blue**, or marked **SS**).
2. 執行 / Run:

```bash
./check_camera.sh
```

- `[OK] USB 3` → 可以進行下一步 / ready for the next step.
- `USB 2` 警告 → 換一個藍色孔；USB-C 接頭可以翻面再插一次；不要用 USB 集線器或延長線。
  `USB 2` warning → try another blue port; flip the USB-C plug and re-insert it; avoid hubs and extension cables.
- `找不到 / not found` → 拔掉重插，等 5 秒再執行一次。
  `not found` → unplug, plug back in, wait 5 seconds, run it again.

---

## 5. 預覽、調整角度 / Preview and adjust the angle

```bash
./preview.sh
```

會跳出 **兩個視窗**：一個是彩色畫面，一個是對齊後的深度畫面。

**Two windows** open: one shows color, the other shows aligned depth.

- 深度畫面如果全黑，勾選視窗裡的 **Dynamic range**。
  If the depth view looks black, tick **Dynamic range** in that window.
- 調好角度後，在終端機按 **`Ctrl+C`**（或關掉兩個視窗）結束預覽。
  When done, press **`Ctrl+C`** in the terminal (or close both windows).
- ⚠️ **開始錄影前一定要先關掉預覽**，因為相機同時只能給一個程式用。
  ⚠️ **Always close the preview before recording**: only one program can use the camera at a time.

---

## 6. 錄影 / Record

```bash
./record.sh 3F_1215_run03
```

- `3F_1215_run03` 是這次錄影的名字，請自己取，只能用英文、數字、`_`、`-`。名字重複會被拒絕，不會覆蓋舊檔。
  `3F_1215_run03` is the name of this recording; choose your own, using only letters, digits, `_` and `-`. A name that already exists is refused, so nothing gets overwritten.
- 看到 `錄影中 / RECORDING` 就開始錄了。 / Recording starts when you see `RECORDING`.
- 按 **`Ctrl+C`** 停止，**等它印出 `完成 / Done`** 再關終端機（需要幾秒鐘把檔案寫完）。
  Press **`Ctrl+C`** to stop, and **wait for `Done`** before closing the terminal (it needs a few seconds to finish the file).

**錄影時看畫面 / Watch while recording:** 開 **另一個** 終端機（`Ctrl+Alt+T`）/ open **another** terminal:

```bash
cd ~/DL_FNAL
./view.sh          # 兩個畫面 / both views
./view.sh color    # 只看彩色 / color only
./view.sh depth    # 只看深度 / depth only
```

關掉這些視窗 **不會** 停止錄影。 / Closing these windows does **not** stop the recording.

**改 FPS / Change FPS**（預設 15，可用 6、15、30、60 / default 15; 6, 15, 30, 60 allowed）:

```bash
./preview.sh 30
./record.sh 3F_1215_run04 30
```

**檔案大小 / File size:** 15 FPS 每分鐘約 **1.4 GB**，30 FPS 約 **2.8 GB**。錄影前確認硬碟空間夠（在專案資料夾裡執行 `df -h .`）。
About **1.4 GB per minute** at 15 FPS, **2.8 GB** at 30 FPS. Check free disk space before recording (run `df -h .` inside the project folder).

---

## 7. 檢查錄好的檔案 / Check the recording

```bash
./bag_info.sh                   # 列出所有錄影與大小 / list all recordings and sizes
./bag_info.sh 3F_1215_run03     # 看某一個的內容 / details of one recording
```

確認以下幾點 / Check that:

- **Duration（長度）** 跟你錄的時間差不多。 / matches how long you recorded.
- 有 **4 個 topic**，每個的 **Count（張數）** 大約等於 `秒數 × FPS`（例如 60 秒 × 15 = 約 900）。
  There are **4 topics**, and each **Count** is roughly `seconds × FPS` (e.g. 60 s × 15 ≈ 900):

| Topic | 內容 / Content |
|---|---|
| `/camera/camera/color/image_raw` | 彩色影像 / color image |
| `/camera/camera/color/camera_info` | 彩色鏡頭參數 / color intrinsics |
| `/camera/camera/aligned_depth_to_color/image_raw` | 對齊彩色的深度（單位 mm）/ depth aligned to color (mm, 16-bit) |
| `/camera/camera/aligned_depth_to_color/camera_info` | 對齊深度的鏡頭參數 / aligned depth intrinsics |

檔案位置 / Files: `bags/3F_1215_run03/`（在專案資料夾裡 / inside the project folder）裡面有一個 `.mcap` 檔和 `metadata.yaml`。整個資料夾一起複製，不要只拿一個檔。
`bags/3F_1215_run03/` contains an `.mcap` file and `metadata.yaml`. Always copy the whole folder.

---

## 8. 播放錄影 / Play back a recording

播放 **不需要相機**，也可以在 preview 或錄影進行中同時播放，不會互相干擾。

Playback **does not need the camera**, and can run while a preview or recording is going on without interfering.

```bash
./play.sh                              # 列出可以播放的錄影（長度、大小）/ list playable recordings (length, size)
./play.sh 3F_1215_run03                # 播放一次 / play once
./play.sh 3F_1215_run03 --loop         # 循環播放 / repeat forever
./play.sh 3F_1215_run03 --rate 0.5     # 半速（2 = 兩倍速）/ half speed (2 = double speed)
./play.sh 3F_1215_run03 --loop --rate 0.5
```

- 會跳出 **兩個視窗**：彩色和對齊深度，跟 preview 一樣。深度全黑時勾選 **Dynamic range**。
  **Two windows** open, color and aligned depth, like preview. Tick **Dynamic range** if depth looks black.
- 在終端機按 **空白鍵** 暫停／繼續。 / Press **Space** in the terminal to pause/resume.
- 播完會自動關閉。要提早結束：按 **`Ctrl+C`**，或關掉兩個視窗。
  It closes by itself when finished. To stop early: press **`Ctrl+C`**, or close both windows.
- 播放不會修改錄影檔。 / Playback never changes the recording.

---

## 9. 常見錯誤 / Common problems

| 看到的訊息 / What you see | 原因與解法 / Cause and fix |
|---|---|
| `preview 還開著，相機被佔用` / `Preview is still running` | 預覽沒關。到預覽的終端機按 `Ctrl+C`，或執行 `./stop.sh`。 / Preview is still open. Press `Ctrl+C` in its terminal, or run `./stop.sh`. |
| `Device or resource busy` / `相機被別的程式佔用` / `Camera is busy` | 相機被別的程式用著（通常是 preview 沒關，或之前的視窗沒正常結束）。執行 `./stop.sh`，還是不行就把相機拔掉重插。 / Something else holds the camera (usually an open preview, or a session that did not exit). Run `./stop.sh`; if it still fails, re-plug the camera. |
| `已經有錄影在進行` / `A recording is already running` | 已經在錄了。要看畫面用 `./view.sh`。 / Already recording. Use `./view.sh` to watch. |
| `找不到相機` / `No RealSense devices were found` / `相機沒有開始送影像` | USB 沒插好或接觸不良。重插、換孔，執行 `./check_camera.sh`。 / Loose cable. Re-plug, try another port, run `./check_camera.sh`. |
| `相機接在 USB 2` / `Camera is on USB 2` | 換藍色 USB 3 孔、USB-C 翻面、不要用集線器。 / Use a blue USB 3 port, flip the USB-C plug, no hubs. |
| `無法連到 Docker` / `permission denied ... docker.sock` | 安裝後沒有登出再登入。登出再登入一次（見第 1 步）。 / You did not log out and back in after installing (step 1). |
| `還沒建 image` / `Image missing` | 先執行 `./build.sh`。 / Run `./build.sh` first. |
| 視窗沒出現 / `cannot connect to X server` / `could not connect to display` | 要在電腦桌面上的終端機執行，不能用 SSH。 / Run from a terminal on the desktop, not over SSH. |
| `已經存在` / `already exists` | 錄影名字重複，換一個名字。 / Name already used; pick another. |
| `Permission denied: ./record.sh` | 執行 `chmod +x *.sh` 一次。 / Run `chmod +x *.sh` once. |
| 深度畫面全黑 / Depth view is black | 勾選 **Dynamic range**。 / Tick **Dynamic range**. |
| `缺 metadata.yaml` / `Not playable (no metadata.yaml)` | 那次錄影沒有正常結束（例如直接關掉終端機），無法用 `./play.sh` 播放。下次錄影請按 `Ctrl+C` 並等到 `Done`。 / That recording did not finish properly (e.g. the terminal was closed), so it cannot be played. Next time press `Ctrl+C` and wait for `Done`. |
| `已經有一個播放視窗開著` / `A playback is already open` | 先在原本的播放終端機按 `Ctrl+C`。 / Press `Ctrl+C` in the terminal that is already playing. |
| `image 是舊的` / `Image is out of date` | 專案更新過，執行 `./build.sh` 一次。 / The project was updated; run `./build.sh` once. |
| 錄影 Count 比預期少很多 / Far fewer frames than expected | 可能是 USB 2 或硬碟太慢。執行 `./check_camera.sh`，改用 15 FPS。 / Probably USB 2 or a slow disk. Run `./check_camera.sh`, use 15 FPS. |

還是不行？把終端機上的訊息整段複製，連同 `./check_camera.sh` 的結果一起傳給負責的工程師。
Still stuck? Copy the whole terminal output, plus the output of `./check_camera.sh`, and send it to the engineer in charge.

---

## 10. 模型訓練（YOLOv8）/ Model training (YOLOv8)

訓練用另一個 Docker 環境（跟錄影分開），在 GPU 上跑。實驗平均分給兩台電腦：**A 機** 和 **B 機** 各跑自己那一份。

Training uses a separate Docker environment (not the recording one) and runs on the GPU. The experiments are split between two computers: **machine A** and **machine B** each run their own share.

### 實驗清單 / Experiments

| 設定檔 / Config (`train/configs/`) | 內容 / What | 機器 / Machine |
|---|---|---|
| `s_ft.yaml` | **基準 / baseline**：yolov8s fine-tune，100% 資料 / data。跑完 `best.pt` 複製到 / copied to `models/baseline_best.pt` | A |
| `m_ft.yaml` | yolov8m fine-tune | A |
| `n_ft.yaml` | yolov8n fine-tune | A |
| `s_ft_lr_low.yaml` | 學習率調小 / smaller learning rate (0.01 → 0.001) | A |
| `s_scratch.yaml` | yolov8s 從零訓練 / from scratch | B |
| `s_ft_data25.yaml` | 25% 訓練資料（每個 bag 各取 25%，val 不變）/ 25% of train data (per bag, val unchanged) | B |
| `s_ft_data50.yaml` | 50% 訓練資料 / 50% of train data | B |
| `s_ft_img960.yaml` | imgsz 960 | B |
| `s_ft_aug_strong.yaml` | 加強資料增強 / stronger augmentation | B |

所有實驗：seed 0、epochs 100、patience 20、imgsz 640（img960 除外）。共用設定都在 [train/configs/_base.yaml](train/configs/_base.yaml)；GPU 記憶體不夠時會自動改用 batch 8 從頭重跑。

All experiments: seed 0, 100 epochs, patience 20, imgsz 640 (except img960). Shared settings are in [train/configs/_base.yaml](train/configs/_base.yaml); if the GPU runs out of memory, the run restarts automatically with batch 8.

**換成真正的資料集 / Switch to the real dataset:** 只改 `_base.yaml` 的 `data:` 一行（例如 `datasets/doors/data.yaml`），所有實驗就會一起換。目前是 Ultralytics 內建的 `coco8`，只是測試用。
Change only the `data:` line in `_base.yaml` (e.g. `datasets/doors/data.yaml`); every experiment follows. It is currently the built-in `coco8`, for testing only.

### 第一次在一台電腦上準備 / First-time setup on a computer

需要 NVIDIA 顯卡、NVIDIA 驅動、Docker（見第 1 步），以及 **NVIDIA Container Toolkit**（讓 Docker 用 GPU）。
Needs an NVIDIA GPU, the NVIDIA driver, Docker (step 1), and the **NVIDIA Container Toolkit** (lets Docker use the GPU).

```bash
# 安裝 NVIDIA Container Toolkit（只需一次）/ install NVIDIA Container Toolkit (once)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
  | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
  | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

取得程式（第一次用 clone，之後用 pull）並建立訓練環境 / Get the code (clone the first time, pull afterwards) and build:

```bash
git clone git@github.com:CRAZY0921/door-light-inspection.git DL_FNAL   # 第一次 / first time
cd DL_FNAL
git pull                       # 之後每次開始前 / before every session afterwards
train/build.sh                 # 檢查 GPU 和 Toolkit，建 image / checks GPU + Toolkit, builds the image
train/smoke_test.sh            # （建議）每個設定跑 1 epoch 確認能跑 / (recommended) 1 epoch per config
```

`build.sh` 若顯示沒有 NVIDIA Container Toolkit 或 Docker 沒設定 NVIDIA runtime，照上面的指令安裝後再跑一次。
If `build.sh` reports a missing Toolkit or Docker not configured for NVIDIA, run the commands above and try again.

資料集不在 git 裡（太大），要另外複製到每台電腦的 `datasets/`。
The dataset is not in git (too large): copy it into `datasets/` on each computer.

### 用 tmux 在背景跑自己那一份 / Run your share in the background with tmux

訓練要跑好幾個小時。用 **tmux**，就算關掉終端機或 SSH 斷線，訓練也會繼續。
Training takes hours. With **tmux** it keeps running even if you close the terminal or SSH disconnects.

```bash
sudo apt install -y tmux       # 只需一次 / once
tmux new -s train              # 開一個叫 train 的 tmux 視窗 / open a tmux session named "train"
cd ~/DL_FNAL
train/run_machine_A.sh         # A 機 / machine A
# 或 / or
train/run_machine_B.sh         # B 機 / machine B
```

- **離開但不中斷 / Leave it running:** 先按 `Ctrl+B`，放開，再按 `D`。 / Press `Ctrl+B`, release, then press `D`.
- **回來看進度 / Come back to check:** `tmux attach -t train`
- **看有沒有在跑 / Is it running?** `tmux ls`

實驗會依序跑；某個實驗失敗不會擋住下一個，最後會列出每個的 OK / FAILED。每個實驗的完整紀錄在 `runs/logs/<實驗名稱>.log`。
Experiments run in order; one failing does not stop the next, and an OK / FAILED list is printed at the end. Full logs: `runs/logs/<experiment>.log`.

**中斷了怎麼辦 / If it was interrupted** (停電、重開機 / power cut, reboot)：再執行一次同一個 `run_machine_X.sh`。已完成的實驗會跳過，做到一半的會從最後一個 epoch 接著跑。
Run the same `run_machine_X.sh` again. Finished experiments are skipped; a half-done one resumes from its last epoch.

### 結果與比較 / Results and comparison

每個實驗的結果在 `runs/<實驗名稱>/`：`weights/best.pt`、`results.csv`（每個 epoch）、`metrics.json`（最終評估）。
Each experiment's results are in `runs/<experiment>/`: `weights/best.pt`, `results.csv` (per epoch), `metrics.json` (final evaluation).

兩台都跑完後，把 B 機的 `runs/` 複製到 A 機（`runs/` 不在 git 裡），再彙整：
When both are done, copy machine B's `runs/` to machine A (`runs/` is not in git), then summarize:

```bash
rsync -av <B機使用者@B機IP>:~/DL_FNAL/runs/ runs/     # 或用隨身碟複製 / or copy with a USB drive
train/summarize.sh
```

會產生 / Produces:
- `runs/summary.csv`、`runs/summary.md`：每個實驗一列，valid 和 test 各一組：mAP@0.5、mAP@0.5:0.95、各類 precision / recall / F1，以及門（open/closed）和燈（on/off）拆開的 precision / recall；另有 ms/張。best.pt 只依 valid 挑選，test（1F）只在訓練完評估一次，不參與訓練。 / one row per experiment, with one set of numbers for valid and one for test: mAP@0.5, mAP@0.5:0.95, per-class precision / recall / F1, and precision / recall for the door (open/closed) and the light (on/off) scored separately; plus ms per image. best.pt is chosen on valid only; test (1F) is evaluated once after training and never used for training.
- `runs/curves_loss.png`、`runs/curves_map.png`：loss 和 mAP 曲線，分成 (a) 預訓練 vs 從零、(b) 模型大小、(c) 資料量、(d) 調參四組，每組都畫基準線方便比較。 / loss and mAP curves in four groups ((a) pretrained vs scratch, (b) model size, (c) data amount, (d) tuning), each with the baseline for reference.

舊版程式訓練的結果（沒有 test 分數或門/燈拆開的分數，例如從 A 機複製來的）：先執行 `train/evaluate.sh`，用各自的 best.pt 重新評估 valid 和 test 並寫回 metrics.json（原檔留一份 metrics.json.orig），再執行 `train/summarize.sh`。不會重新訓練。 / Results trained with an older version (no test scores or no door / light split, e.g. copied from machine A): run `train/evaluate.sh` first. It re-evaluates each best.pt on valid and test and writes the scores back into metrics.json (the original is kept as metrics.json.orig). Then run `train/summarize.sh`. Nothing is retrained.

錯誤分析 / Error analysis: `train/error_analysis.sh`（預設用 runs/s_ft/weights/best.pt 預測 test，信心 >= 0.25、IoU >= 0.5）把標註（綠）和預測（紅）畫在一起，只輸出有錯的圖到 `error_check/`，清單在 `error_check/errors.csv`，統計在 `error_check/summary.txt`。只有主要門口有標註，所以 extra_other 可能是沒標的門。 / predicts test with runs/s_ft/weights/best.pt by default (conf >= 0.25, IoU >= 0.5), draws labels (green) and predictions (red), writes only images with a mistake to `error_check/`, the list to `errors.csv` and the counts to `summary.txt`. Only the main doorway is labelled, so extra_other can be an unlabelled door.

只跑一個實驗 / Run a single experiment: `train/train.sh train/configs/s_ft.yaml`（`--force` 從頭重跑 / start over）.

---

## 給技術人員 / Technical notes

- Image: `ros:humble-ros-base` + `ros-humble-realsense2-camera`, `ros-humble-rqt-image-view`, `ros-humble-rosbag2-storage-mcap` (see [Dockerfile](Dockerfile)).
- Camera launch: `rs_launch.py` with `align_depth.enable:=true enable_sync:=true`, color and depth at `640x480x<FPS>`, infra and pointcloud off ([docker/common.sh](docker/common.sh)).
- Containers run with `--privileged -v /dev:/dev`, X11 via `xhost +local:docker`, `-e DISPLAY`, `-v /tmp/.X11-unix:/tmp/.X11-unix`, and the project's `bags/` folder mounted at `/bags`. The path is computed from where the scripts are ([scripts/lib.sh](scripts/lib.sh)), so the project can be cloned anywhere; the folder is created if missing.
- Container names: `rs_preview`, `rs_record`, `rs_play`. `view.sh` runs `docker exec` into `rs_record`.
- `play.sh` runs `ros2 bag play` (`--loop`, `--rate`) with two `rqt_image_view` windows, without `--privileged` or `/dev`, with `bags/` mounted read-only, and with `--network none` + `ROS_LOCALHOST_ONLY=1` so played-back topics cannot reach a preview or recording running at the same time. The container exits when playback ends, on Ctrl+C, or when both windows are closed.
- On Ctrl+C, `ros2 bag record` stops first, then the camera; bag files are `chown`ed to the host user.
- Environment overrides: `FPS=30`, `STORAGE=sqlite3` (writes `.db3` instead of `.mcap`), `BAG_DIR=/mnt/ssd/bags` (to record somewhere other than the project's `bags/`), `IMAGE_NAME=...`.
- `.gitignore` excludes `*.bag`, `*.db3`, `*.mcap`, the `bags/` folder, and other recording files, so recordings are never pushed by accident.
