# KeepassA Fork 的 OneDrive 配置和 APK 构建

## Microsoft Entra

在应用注册中打开对应的应用。此 fork 使用个人 Microsoft 账户。客户端 ID 是公开标识符，无需创建客户端密码。

| 项目 | 这份 fork 的默认值 |
| --- | --- |
| 应用程序（客户端）ID | `13678a9d-36dc-4b31-89a0-929f0db00fe1` |
| Android 包名 | `io.github.ldkfinal108888max.kpa` |
| Android 签名哈希（Base64） | `BUlau5o+JZwSYlofUA7BSV2gf/E=` |
| 应用内的回调 URI | `msauth://io.github.ldkfinal108888max.kpa/BUlau5o%2BJZwSYlofUA7BSV2gf%2FE%3D` |
| Microsoft Graph 委托权限 | `User.Read` 和 `Files.ReadWrite.AppFolder` |

1. 在 [Microsoft Entra](https://entra.microsoft.com/) 的「应用注册」中选择应用，进入「身份验证」，添加 Android 平台。填写包名和原始签名哈希，包括末尾的等号，保存配置。表中 URI 是编码后的应用配置，不能填入签名哈希栏。
2. 在「API 权限」中添加上表的两个 Microsoft Graph 委托权限。个人账号在首次登录时按页面提示授权。
3. 登录后在新应用的 OneDrive 专用目录用测试库验证新建、刷新、修改、重新下载和解锁。旧应用的专用文件夹与新注册的应用彼此独立。不要公开上传原始调试日志。

## 自动签名

在[仓库的 Actions Secrets](https://github.com/ldkfinal108888-max/KeepassA/settings/secrets/actions) 添加下列两个 repository secrets。仅在信任工作流和仓库写入者的情况下配置。不要把值写到文件区、Issue、普通 Variables 或聊天消息中。

- `ANDROID_KEYSTORE_B64` 为与上方证书匹配的 PKCS12 文件的 Base64 内容。密钥别名为 `keepassa`。
- `ANDROID_KEYSTORE_PASSWORD` 为该专用密钥库的密码，私钥密码与之相同。请分开保管密钥库和密码。

本仓库默认使用上方客户端 ID 和签名。其他维护者可以在自己的 fork 中设置 Actions Variables `MSAL_CLIENT_ID` 和 `MSAL_SIGNATURE_HASH`，并在自己的 Entra 应用中注册对应的回调。设置 Variables 会覆盖默认值。

## 构建和安装

进入 [Build KeepassA APK](https://github.com/ldkfinal108888-max/KeepassA/actions/workflows/build-apk.yml)，选择 Run workflow，在 master 上启动。仅修改 Secrets 时需要手动触发。下载该次运行的 Artifacts，解压后检查 SHA256SUMS。产物保留 14 天。

- `signed` 包含已验证签名、可安装的 ARM64 APK。
- `unsigned` 表示未配置签名，须用同一把匹配的私钥离线签名。只设置一个密钥或证书不匹配时工作流会失败，不会自动换成临时签名。
- 旧版测试包可能使用不同证书。若无法覆盖安装，先将数据库及密钥文件备份到应用目录外并验证可打开，再卸载旧的 KeepassA Fork。Google Play 官方版可保留。

构建使用 JDK 17、Android SDK 35 和 ARM64。CI 工作目录会禁用 Firebase 上报、混淆及资源压缩。上游指定的四个内部组件 0.4.3 版未在 Maven Central 提供，CI 采用公开的 0.4.0 版并适配接口。请先用无真实凭据的测试库验证。

参考 [MSAL Android 配置](https://learn.microsoft.com/en-us/entra/msal/android/msal-configuration) 和 [OneDrive 应用文件夹](https://learn.microsoft.com/en-us/graph/onedrive-sharepoint-appfolder)。
