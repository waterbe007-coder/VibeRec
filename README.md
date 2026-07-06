# VibeRec

基于 bilibili 用户行为数据的个性化视频推荐。扫码登录后采集观看与收藏记录，结合 Keras 排序模型（宽深结构 + 注意力）分析兴趣标签，并从热门榜与首页推荐流中筛选更匹配的内容。

> **免责声明**：本项目仅供学习与研究，请遵守 [bilibili 用户协议](https://www.bilibili.com/protocal/licence.html) 及相关法律法规，勿用于批量爬取、商业用途或任何可能干扰平台正常运行的行为。使用本项目产生的后果由使用者自行承担。

## 功能

- 扫码登录，会话本地保存
- 兴趣标签云：根据观看历史与收藏生成可视化画像
- 榜单推荐：对热门榜视频计算匹配度并排序
- 发现更多：从首页推荐流挖掘潜在感兴趣内容
- 每条结果展示匹配度分数

## 环境要求

- Python 3.9 – 3.12（推荐 3.12）
- Windows / macOS / Linux

## 快速开始

```bash
git clone https://github.com/waterbe007-coder/VibeRec.git
cd VibeRec

python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

启动后在浏览器打开 [http://127.0.0.1:9200](http://127.0.0.1:9200)，按页面提示扫码登录即可。

> 若 9200 端口被占用，可在 `src/viberec/settings.py` 中修改 `APP_PORT`。

> 首次使用「榜单推荐」或「发现更多」时会训练模型，耗时较长，属正常现象。

## 项目结构

```
VibeRec/
├── main.py                 # 启动入口
├── requirements.txt        # 依赖清单
├── README.md               # 项目说明
├── LICENSE                 # 开源许可
├── scripts/                # 辅助脚本
├── src/viberec/
│   ├── fetchers/           # B 站数据拉取
│   ├── ml/                 # 推荐模型与排序
│   ├── web/                # 路由与登录
│   └── ui/                 # 页面与静态资源
└── var/                    # 运行时数据（不入库）
    ├── session/            # 登录 Cookie
    ├── cache/              # 行为数据缓存
    └── models/             # 模型权重
```

## API 路由

| 路径 | 说明 |
|------|------|
| `/` | 首页，自动跳转登录或工作台 |
| `/signin` | 扫码登录 |
| `/studio` | 兴趣工作台 |
| `/auth/poll` | 登录状态轮询 |
| `/auth/signout` | 退出登录 |
| `/api/suggest/trending` | 榜单推荐 |
| `/api/suggest/discover` | 发现更多 |

## 技术栈

- **Web**：Flask、Jinja2、requests
- **模型**：TensorFlow / Keras、scikit-learn、NumPy
- **可视化**：matplotlib（训练曲线）、TagCanvas（标签云）

行为数据通过 bilibili 网页 API 获取，接口说明参考 [bilibili-API-collect](https://github.com/SocialSisterYi/bilibili-API-collect)。

## 致谢

- [bilibili-API-collect](https://github.com/SocialSisterYi/bilibili-API-collect) — bilibili API 文档
- [TagCanvas](https://www.goat1000.com/tagcanvas.php) — 标签云组件（LGPL-3.0，见 `src/viberec/ui/assets/js/tagcanvas.min.js`）

## License

[MIT](LICENSE)
