---
类型: 工具
状态: 进行中
标签: [配置, 本地模型, 出图, ComfyUI, 待整理]
创建: 2026-12-10
适用范围: 待处理
文档角色: 参考
检索策略: 材料处理
事实截止: 2026-12-10
最后核验: 2026-12-12
来源: 本机 RTX 3060 Laptop 6GB 实机安装 + 实测出图
---

# SDXL 本地出图环境（2026-12-10）

> 目标：在本机 6 GB 显存上跑通 SDXL 写实出图。全部命令为实机执行通过，可直接复现。

## 0 一句话

`D:\ComfyUI` 下用「模型总库 + 便携版 ComfyUI」分离结构，主模型 RealVisXL V5.0 fp16，1024×1024 / 25 步实测 **48.4 秒**首图，6 GB 显存无 OOM。

## 1 最终目录结构

```
D:\ComfyUI\
├─ models\                                  ← 模型总库，换前端不用重下
│  ├─ checkpoints\  RealVisXL_V5.0_fp16.safetensors    6.46 GB
│  ├─ vae\  loras\  embeddings\  controlnet\  upscale_models\
└─ ComfyUI_windows_portable\                ← 便携包，自带 Python
   ├─ run_nvidia_gpu.bat                    ← 启动脚本
   ├─ python_embeded\                       ← 独立解释器，不动系统 Python
   └─ ComfyUI\extra_model_paths.yaml        ← 指向上面的 models 总库
```

**关键设计**：模型只放一处，ComfyUI 通过 `extra_model_paths.yaml` 引用。升级 ComfyUI 版本或换前端时，模型不需要重新下载或搬动。

## 2 组件与版本

| 组件 | 版本 | 位置 |
|---|---|---|
| 显卡 | RTX 3060 Laptop 6 GB | 实际可用 6144 MB |
| ComfyUI | v0.48.0 便携包 | `D:\ComfyUI\ComfyUI_windows_portable` |
| 主模型 | RealVisXL V5.0 fp16（含 VAE 和双 CLIP） | `D:\ComfyUI\models\checkpoints` |
| aria2 | 1.37.0（winget 安装） | `%LOCALAPPDATA%\Microsoft\WinGet\Packages\aria2.aria2_...\aria2c.exe` |
| 解压工具 | bsdtar 3.8.9（系统自带，可直接解 .7z） | 无需装 7-Zip |

## 3 复现步骤

### 3.1 下载模型

```powershell
& "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\aria2.aria2_Microsoft.Winget.Source_8wekyb3d8bbwe\aria2-1.37.0-win-64bit-build1\aria2c.exe" `
  -x 16 -s 16 -k 1M -c --file-allocation=none `
  -d "D:\ComfyUI\models\checkpoints" -o "RealVisXL_V5.0_fp16.safetensors" `
  "https://hf-mirror.com/SG161222/RealVisXL_V5.0/resolve/main/RealVisXL_V5.0_fp16.safetensors"
```

`-x 16` 是必须的：单连接只有 685 KB/s，16 连接可到 5.7 MB/s。

### 3.2 装 ComfyUI

```powershell
aria2c -x 16 -s 16 -c -d "D:\ComfyUI" -o "ComfyUI_windows_portable_nvidia.7z" `
  "https://github.com/comfyanonymous/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z"

tar -xf "D:\ComfyUI\ComfyUI_windows_portable_nvidia.7z" -C "D:\ComfyUI"
```

### 3.3 接入模型总库

`ComfyUI\extra_model_paths.yaml`：

```yaml
trae_shared:
    base_path: D:/ComfyUI/models
    checkpoints: checkpoints
    vae: vae
    loras: loras
    embeddings: embeddings
    controlnet: controlnet
    upscale_models: upscale_models
```

启动脚本 `run_nvidia_gpu.bat` 保持原样即可：

```
.\python_embeded\python.exe -s ComfyUI\main.py --windows-standalone-build
```

## 4 出图参数（RealVisXL V5.0 实测可用）

| 项 | 值 |
|---|---|
| 分辨率 | 1024×1024（竖图 832×1216） |
| 步数 | 25 |
| CFG | 5.0（范围 4.5~6，超过 7 画面发硬） |
| 采样器 | `dpmpp_2m` |
| 调度器 | `karras` |
| batch | 1 |

负面提示词：

```
worst quality, low quality, jpeg artifacts, blurry, deformed, extra fingers, bad anatomy, watermark, text, signature
```

## 5 踩坑记录（四个，全部实际遇到）

### 5.1 HF 仓库文件名和 Civitai 不一致

HF 的 `SG161222/RealVisXL_V5.0` 是 **diffusers 目录结构 + 两个整包文件**：
`RealVisXL_V5.0_fp16.safetensors`（6.46 GB）和 `RealVisXL_V5.0_fp32.safetensors`（12.92 GB）。

网上流传的 `realvisxlV50_v50Bakedvae.safetensors` 是 **Civitai 的命名，HF 仓库里根本不存在**，会报 `File not found in repository`。

ComfyUI 用 fp16 那个即可，fp32 别下。

查真实文件名的方法：

```powershell
py -3.14 -c "from huggingface_hub import HfApi; [print(f) for f in HfApi().list_repo_files('SG161222/RealVisXL_V5.0')]"
```

### 5.2 `python` 被 MSYS2 抢走

本机 PATH 里 `C:\msys64\ucrt64\bin\python.exe` 排在第一位，导致 `python` 指向 MSYS2 的 MinGW 构建版，而 `huggingface_hub` 装在官方 3.14 里，于是报 `No module named 'huggingface_hub'`。

**结论：本机一律用 `py -3.14` 调用官方解释器，不要直接敲 `python`。**

### 5.3 Xet 存储导致 hf 客户端卡死 0 字节

HF 部分仓库托管在 Xet 后端，镜像会 302 跳到 `cas-bridge.xethub.hf.co`。`huggingface_hub` 在设置 `HF_HUB_DISABLE_XET=1` 后无法正确跟随该跳转，表现为**一直 0 字节且不报错**。

**结论：hf-mirror 下大模型一律用 aria2 16 线程下载**，不要用 `hf download`。
注意也不要设 `HF_HUB_ENABLE_HF_TRANSFER=1`（Python 3.14 常没有 hf_transfer 的 wheel）。

### 5.4 ComfyUI v0.48 已移除 `--normalvram`

旧教程让加 `--normalvram`，新版会直接报 `unrecognized arguments`。现在显存模式只有
`[--gpu-only | --highvram | --lowvram | --novram | --cpu]`，且默认就是动态显存管理（日志里显示 `Set vram state to: NORMAL_VRAM` + `DynamicVRAM support detected`）。

**结论：不加任何显存参数，就是正确配置。**

## 6 实测性能（6 GB 显存）

| 阶段 | 占用 |
|---|---|
| UNet（SDXL） | 4896 MB Staged |
| CLIP（双编码器） | 1560 MB |
| VAE | 159 MB |
| 首图总耗时 | 48.4 秒（含首次从磁盘加载模型） |

动态显存会分时换入换出，三者合计超过 6 GB 但不报错。

## 7 6 GB 的硬边界（别踩）

- 分辨率别超过约 **1.0 MP**，1024×1536 会 OOM；要放大用单独的放大节点分步做
- batch size 固定 1
- 同时挂 **2 个以上 LoRA** 会接近显存极限
- RealVisXL 的 fp16 整包**已内置 VAE**，不要再接 `VAELoader`，否则画面发灰

## 8 下一步

- [ ] 加一个写实 LoRA（皮肤 / 光影类），验证 1 个 LoRA 下的显存余量
- [ ] 固定一组自用提示词模板 + 常用 seed，写实出图效果 80% 来自提示词结构
- [ ] 需要更快出图时补 `RealVisXL_V5.0_Lightning`（4~6 步，CFG 1~2）
- [ ] 需要图内中文文字时再上 Z-Image Turbo（6 GB 属边界，需 GGUF 量化）
