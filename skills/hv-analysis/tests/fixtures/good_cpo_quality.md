# CPO 测试好样例

## 1、技术路线补课

正文里的 <a class="term-xref" href="#term-e3">SerDes<sup>E3</sup></a>、<a class="term-xref" href="#term-e4">DSP<sup>E4</sup></a> 和 <a class="term-xref" href="#term-e5">EML/硅光光芯片<sup>E5</sup></a> 是 CPO 报告的基础概念。

<div class="heuristic-card heuristic-market">
  <div class="heuristic-label">启发式提问｜市场追问</div>
  <div class="heuristic-body">读一家公司说自己布局 1.6T 时，应该追问它掌握的是 DSP、EML/硅光光芯片、封装、良率还是客户认证？</div>
</div>

## 2、附注：术语速查与延伸阅读

### 2.1 术语速查

| 术语 | 首次出现 | 短解释 | 展开编号 |
| --- | --- | --- | --- |
| <span id="term-e3">E3 SerDes</span> | 1 | 高速串行收发器，负责芯片间高速电信号传输。 | E3 |
| <span id="term-e4">E4 DSP</span> | 1 | 数字信号处理芯片，用来补偿高速链路中的信号损伤。 | E4 |
| <span id="term-e5">E5 EML/硅光光芯片</span> | 1 | 光模块内完成电光转换的关键器件路线。 | E5 |

### 2.2 展开解释

#### E3 SerDes

它是什么：高速串行收发器。
它在系统里怎么运转：把并行数据转成高速串行信号并恢复时钟。
谁受它约束：交换芯片、光模块、板级链路和系统设计。
为什么影响项目判断：SerDes 速率和功耗决定带宽密度和互连成本。
易误解点：SerDes 能力和光口能力需要分别验证。

#### E4 DSP

它是什么：数字信号处理芯片。
它在系统里怎么运转：处理均衡、误码控制、FEC 协同和链路适配。
谁受它约束：光模块厂商、交换机厂商和云厂商网络团队。
为什么影响项目判断：DSP 决定高速链路的可用距离、功耗和成本结构。
易误解点：DSP 能力强并不自动等于整机链路稳定。

#### E5 EML/硅光光芯片

它是什么：两类主流光芯片路线。
它在系统里怎么运转：完成电信号到光信号的转换。
谁受它约束：芯片、封装、测试和良率团队。
为什么影响项目判断：路线选择影响功耗、集成度、供应链和量产节奏。
易误解点：路线名称无法替代客户侧验证结果。

### 2.3 延伸阅读材料

| 类型 | 材料 | 为什么读 | 读哪一段 | 回答什么问题 |
| --- | --- | --- | --- | --- |
| 标准/联盟 | <span class="doc-ref"><a href="https://www.oiforum.com/">OIF technical work</a></span> | 看互连标准的约束 | CEI 相关材料 | SerDes 速率如何进入系统约束 |
| 厂商技术文档 | <span class="doc-ref"><a href="https://www.broadcom.com/">Broadcom optical networking resources</a></span> | 看产业化叙事 | optical networking resources | 芯片和模块如何共同演进 |
| 学术/arXiv/论文 | <span class="doc-ref"><a href="https://arxiv.org/">arXiv optical interconnect search</a></span> | 看技术路线争议 | 近年 optical interconnect 论文 | 光 I/O 为什么被重新讨论 |
| X/thread/公开讨论 | <span class="doc-ref"><a href="https://x.com/search?q=CPO%20optical%20interconnect">X: CPO optical interconnect</a></span> | 看工程师和市场讨论 | 最新高互动 threads | 市场叙事如何表达瓶颈 |
| podcast/interview/talk | <span class="doc-ref"><a href="https://www.youtube.com/results?search_query=co-packaged+optics+interview">CPO talks/interviews</a></span> | 听产业角色解释取舍 | 近期访谈 | 谁在推动 CPO 落地 |
