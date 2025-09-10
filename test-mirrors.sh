#!/bin/bash
# 镜像源速度测试脚本

echo "🌐 镜像源速度测试"
echo "===================="

# 测试apt镜像源
echo
echo "📦 APT镜像源测试:"
echo "1. 官方源 (deb.debian.org)"
time_official=$(curl -o /dev/null -s -w '%{time_total}\n' http://deb.debian.org/ 2>/dev/null || echo "999")

echo "2. 阿里云源 (mirrors.aliyun.com)"
time_aliyun=$(curl -o /dev/null -s -w '%{time_total}\n' http://mirrors.aliyun.com/ 2>/dev/null || echo "999")

echo "3. 清华源 (mirrors.tuna.tsinghua.edu.cn)"
time_tsinghua=$(curl -o /dev/null -s -w '%{time_total}\n' http://mirrors.tuna.tsinghua.edu.cn/ 2>/dev/null || echo "999")

echo "4. 网易源 (mirrors.163.com)"
time_163=$(curl -o /dev/null -s -w '%{time_total}\n' http://mirrors.163.com/ 2>/dev/null || echo "999")

echo
echo "APT源响应时间:"
echo "  官方源: ${time_official}s"
echo "  阿里云: ${time_aliyun}s"
echo "  清华源: ${time_tsinghua}s"
echo "  网易源: ${time_163}s"

# 测试PyPI镜像源
echo
echo "🐍 PyPI镜像源测试:"
echo "1. 官方源 (pypi.org)"
time_pypi_official=$(curl -o /dev/null -s -w '%{time_total}\n' https://pypi.org/ 2>/dev/null || echo "999")

echo "2. 阿里云源 (mirrors.aliyun.com/pypi)"
time_pypi_aliyun=$(curl -o /dev/null -s -w '%{time_total}\n' https://mirrors.aliyun.com/pypi/ 2>/dev/null || echo "999")

echo "3. 清华源 (pypi.tuna.tsinghua.edu.cn)"
time_pypi_tsinghua=$(curl -o /dev/null -s -w '%{time_total}\n' https://pypi.tuna.tsinghua.edu.cn/ 2>/dev/null || echo "999")

echo "4. 豆瓣源 (pypi.douban.com)"
time_pypi_douban=$(curl -o /dev/null -s -w '%{time_total}\n' https://pypi.douban.com/ 2>/dev/null || echo "999")

echo
echo "PyPI源响应时间:"
echo "  官方源: ${time_pypi_official}s"
echo "  阿里云: ${time_pypi_aliyun}s"
echo "  清华源: ${time_pypi_tsinghua}s"
echo "  豆瓣源: ${time_pypi_douban}s"

# 测试GitHub代理
echo
echo "🔗 GitHub代理测试:"
echo "1. 直连 (github.com)"
time_github_direct=$(curl -o /dev/null -s -w '%{time_total}\n' https://github.com/ 2>/dev/null || echo "999")

echo "2. ghproxy (ghproxy.com)"
time_github_proxy1=$(curl -o /dev/null -s -w '%{time_total}\n' https://ghproxy.com/ 2>/dev/null || echo "999")

echo "3. mirror.ghproxy (mirror.ghproxy.com)"
time_github_proxy2=$(curl -o /dev/null -s -w '%{time_total}\n' https://mirror.ghproxy.com/ 2>/dev/null || echo "999")

echo
echo "GitHub代理响应时间:"
echo "  直连:   ${time_github_direct}s"
echo "  ghproxy: ${time_github_proxy1}s"
echo "  mirror:  ${time_github_proxy2}s"

# 推荐最快的镜像源
echo
echo "🏆 推荐配置:"
echo "===================="

# 找出最快的APT源
apt_sources=("$time_official:官方源" "$time_aliyun:阿里云" "$time_tsinghua:清华源" "$time_163:网易源")
apt_fastest=$(printf '%s\n' "${apt_sources[@]}" | sort -n | head -1 | cut -d':' -f2)

# 找出最快的PyPI源
pypi_sources=("$time_pypi_official:官方源" "$time_pypi_aliyun:阿里云" "$time_pypi_tsinghua:清华源" "$time_pypi_douban:豆瓣源")
pypi_fastest=$(printf '%s\n' "${pypi_sources[@]}" | sort -n | head -1 | cut -d':' -f2)

# 找出最快的GitHub代理
github_sources=("$time_github_direct:直连" "$time_github_proxy1:ghproxy" "$time_github_proxy2:mirror")
github_fastest=$(printf '%s\n' "${github_sources[@]}" | sort -n | head -1 | cut -d':' -f2)

echo "最快的APT源: $apt_fastest"
echo "最快的PyPI源: $pypi_fastest"
echo "最快的GitHub代理: $github_fastest"

echo
echo "🚀 部署建议:"
if [[ "$time_aliyun" < 3.0 ]] || [[ "$time_tsinghua" < 3.0 ]] || [[ "$time_163" < 3.0 ]]; then
    echo "✅ 检测到国内网络环境，建议使用:"
    echo "   ./deploy-docker-only.sh deploy-cn"
else
    echo "🌐 检测到国际网络环境，建议使用:"
    echo "   ./deploy-docker-only.sh deploy"
fi

echo
echo "💡 如果构建很慢，可以尝试:"
echo "   - 手动指定: ./deploy-docker-only.sh deploy-cn"
echo "   - 或使用标准版: ./deploy-docker-only.sh deploy"