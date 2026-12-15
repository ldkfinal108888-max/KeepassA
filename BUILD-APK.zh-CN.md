# KeepassA Fork 测试包

进入 [Build KeepassA APK](https://github.com/ldkfinal108888-max/KeepassA/actions/workflows/build-apk.yml)，选择 Run workflow，在 master 上启动。构建成功后，在该次运行页面底部的 Artifacts 下载 KeepassA-arm64 压缩包，解压后得到 APK 和 SHA256SUMS。请先用没有真实密码的测试库验证读写。

- 测试版包名为 `com.lyy.keepassa.fork`，可与原版并存。产物面向 ARM64，保留 14 天。
- 每次未配置签名的构建都会生成新的临时密钥。新包无法直接覆盖使用其他密钥签名的旧包。卸载前请先把数据库及所需密钥文件备份到应用目录外，并核实备份可打开。
- 构建只在临时工作区中调整包名、签名和依赖，关闭 Firebase 上报、混淆及资源压缩。四个 `me.laoyuyu.keepassa` 组件使用 Maven Central 公开的 0.4.0 版，原项目指定 0.4.3。请勿将测试包当作生产密码库的唯一副本。

## 为后续版本保留同一签名

在自己的电脑上创建专用 PKCS12 密钥库并离线备份。使用别名 `keepassa`，私钥密码与密钥库密码相同。不要使用上游、其他应用的签名密钥或数据库主密码。

```powershell
keytool -genkeypair -storetype PKCS12 -keystore keepassa-fork.p12 -alias keepassa -keyalg RSA -keysize 3072 -validity 10000
[Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path .\keepassa-fork.p12).Path)) | Set-Clipboard
```

在 GitHub 仓库 Settings → Secrets and variables → Actions → Secrets 中添加两个 repository secrets。将剪贴板中的内容保存为 `ANDROID_KEYSTORE_B64`，将密钥库密码保存为 `ANDROID_KEYSTORE_PASSWORD`，然后清空剪贴板。不要将密钥库、Base64 文本、密码或 local.properties 提交到仓库。只有在信任仓库的代码、维护者和工作流时才配置签名。

## 配置 OneDrive 登录

1. 配好固定签名后运行一次工作流。在 Configure isolated fork build and signing 步骤查看 Android package 和 MSAL signature hash。两者均为公开信息，签名哈希与私钥不同。
2. 在 Microsoft Entra 注册支持个人 Microsoft 账户的应用。在身份验证平台添加 Android，填写上述包名和签名哈希。核对生成的重定向 URI 与构建日志一致。
3. 添加 Microsoft Graph 委托权限 `User.Read` 和 `Files.ReadWrite.AppFolder`。在 GitHub 仓库 Settings → Secrets and variables → Actions → Variables 添加 `MSAL_CLIENT_ID`，填应用程序（客户端）ID。不要创建或提交客户端密码。
4. 重新运行工作流。新注册的应用有自己的 OneDrive 应用文件夹。用测试库检查新建、刷新列表、修改、重新下载和解锁，确认无误后再决定是否复制正式库。不要公开上传原始日志，其中可能包含临时下载链接。

参考 [MSAL Android 配置](https://learn.microsoft.com/en-us/entra/msal/android/msal-configuration) 和 [OneDrive 应用文件夹](https://learn.microsoft.com/en-us/graph/onedrive-sharepoint-appfolder)。
