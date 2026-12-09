# 夏普比率与 t 检验 t 值的关系（一）：定义与核心恒等式

## 一、符号与口径约定

先把所有量和口径固定下来，否则后面所有恒等式都会因为定义不一致而失效。

### 1.1 夏普比的定义：差分收益口径

夏普比衡量的是「每单位风险的相对收益」。这里的「相对收益」在 Sharpe 的定义里就是**差分收益（differential return）**——基金收益与基准收益的逐期之差。设策略在第 $t$ 期的收益为 $R_t$、同期基准的收益为 $B_t$，共 $n$ 期，差分收益记为 $D_t$：

$$D_t = R_t - B_t,\qquad t = 1, 2, \ldots, n$$

**Sharpe 的原定义并不把基准限定为无风险利率**——论文原文写的是「a benchmark portfolio or security」，即基准可以是无风险资产，也可以是任意参照组合<sup><a href="#1-sharpe-1994">[1]</a></sup>。比率本身只有一个：

$$S = \frac{E[D_t]}{\sqrt{\operatorname{Var}(D_t)}}$$

区别落在**名字**上，而名字是惯例：基准取无风险利率（记为 $R_f$）时，这个比值被直接叫作**夏普比**（分子是超额收益 $R_t-R_f$，分母是组合自身的波动率）；基准取风险组合时，行业里常另称**信息比率**（information ratio，分母相应叫跟踪误差），Goodwin (1998) 也主张把信息比率当作更一般的度量、夏普比是它在无风险基准下的特例<sup><a href="#2-goodwin-1998">[2]</a></sup>。

**本文采用 Sharpe 本人的用法：不论基准取什么，都把这个比值称为夏普比。** 他原文的基准本就是「a benchmark portfolio or security」，并没有按基准把名称切开；因此本文后文出现的「夏普比」，在基准换成市场指数时，等同于行业口径下的信息比率。

顺带分清两个易混的词：**超额收益**专指减无风险利率的那部分（$R_t-R_f$），减市场基准得到的那部分叫主动收益（相对收益）。

**全文的推导都直接建立在 $D_t$ 这个一般形式上**，结论对任意基准成立，因此下文不再区分基准种类。

样本均值与样本标准差（分母取 $n-1$，即无偏样本方差）：

$$\bar{D} = \frac{1}{n}\sum_{t=1}^{n} D_t, \qquad s_D = \sqrt{\frac{1}{n-1}\sum_{t=1}^{n}(D_t - \bar{D})^2}$$

**样本夏普比率**定义为：

$$\hat{S} = \frac{\bar{D}}{s_D}$$

这里有三个容易混淆的口径，先说明：

1. **分子分母必须是同一条差分序列**。基准取无风险利率、市场指数或任意参照组合都可以，但 $\bar{D}$ 与 $s_D$ 必须来自同一条 $D_t$：把分母换成基准自身的波动、或把分子换成基金自身的均值，得到的都不是夏普比。
2. **样本标准差取 $n-1$，这是定义口径**。夏普比只有一种定义，其中的标准差就是样本标准差（分母 $n-1$）：Sharpe 定义的事后夏普（ex post，指用已实现的历史数据算出的那个比值；与之相对的是用预期收益与预测波动算出的**事前夏普** ex ante），分子是差分收益的样本均值、分母是差分收益的样本标准差<sup><a href="#1-sharpe-1994">[1]</a></sup>。不存在除以 $n$ 的另一种夏普比定义——把分母换成总体标准差（除以 $n$）只会得到一个有偏的量，属口径偏差，不是第二种定义。
3. **本文只讨论「每期」口径**。上面的 $\hat{S}$ 是每期夏普，全文不做任何时间尺度换算；跨频率比较所需的年化口径不在本文范围内。

---

## 二、核心恒等式：$t = \sqrt{n}\,\hat{S}$

### 2.1 检验什么

记差分收益的总体均值为 $\mu=E[D_t]$、总体方差为 $\sigma^2=\operatorname{Var}(D_t)$（$\sigma$ 即总体标准差），考虑对「平均差分收益是否为正」做单样本 t 检验：

$$H_0: \mu \le 0 \qquad \text{vs} \qquad H_1: \mu > 0$$

**金融研究关心的是「策略是否真的赚钱」，即 $\mu>0$ 这一侧，所以用单侧检验。**

注意 $\mu = 0$ 等价于总体夏普 $S = \mu/\sigma = 0$（假设 $\sigma>0$）。

t 统计量的定义是「估计值减去代入检验的常数，再除以估计值的标准误」：

$$t = \frac{\bar{D} - \mu_0}{s_D/\sqrt{n}}$$

这里的 $\mu_0$ 是**统计量里代入的一个常数**，别和总体均值 $\mu$ 混为一谈：原假设 $H_0:\ \mu \le 0$ 说的是 $\mu$，而 $\mu_0$ 要等检验方法定下来才确定取值。

$H_0$ 是**复合假设**（$\mu\le0$ 有无穷多个取值），所以 $\mu_0$ 要自己选定。**按边界取 $0$ 是单侧检验的标准做法**<sup><a href="#3-karlin--rubin-1956">[3]</a></sup>。结论是取 $\mu_0=0$：

$$t = \frac{\bar{D}}{s_D/\sqrt{n}}$$

于是检验「平均差分收益是否显著为正」用的就是 $\sqrt n\,\bar D/s_D$——它与样本夏普比 $\hat S=\bar D/s_D$ 只差一个 $\sqrt n$（下一节）。

### 2.2 代数推导

把分母里的 $\sqrt{n}$ 翻上去：

$$t = \frac{\bar{D}}{s_D/\sqrt{n}} = \frac{\bar{D}\sqrt{n}}{s_D} = \sqrt{n}\cdot\frac{\bar{D}}{s_D}$$

而 $\dfrac{\bar{D}}{s_D}$ 正是样本夏普 $\hat{S}$，于是得到**核心恒等式**：

$$\boxed{\,t = \sqrt{n}\,\hat{S}\,} \qquad \Longleftrightarrow \qquad \boxed{\,\hat{S} = \frac{t}{\sqrt{n}}\,}$$

**一句话解释**：t 统计量衡量「均值偏离 0 有多少个标准误」，夏普比率衡量「均值是波动率的多少倍」，而均值的标准误恰好等于 $s_D/\sqrt{n}$，两者只差一个 $\sqrt{n}$ 的缩放因子。

---

## 参考文献

### [1] Sharpe (1994)

Sharpe, William F. “The Sharpe Ratio.” *The Journal of Portfolio Management*, 1994, 21(1): 49–58. DOI: [10.3905/jpm.1994.409501](https://doi.org/10.3905/jpm.1994.409501). 作者官网重印版（全文）：<https://web.stanford.edu/~wfsharpe/art/sr/sr.htm>。本文第 1.1 节关于基准取法的表述、第 1 节的 $n-1$ 样本标准差口径，以及第 2 节的恒等式 $t=\sqrt{n}\,\hat{S}$ 均出自此文。

### [2] Goodwin (1998)

Goodwin, Thomas H. “The Information Ratio.” *Financial Analysts Journal*, 1998, 54(4): 34–43. DOI: [10.2469/faj.v54.n4.2196](https://doi.org/10.2469/faj.v54.n4.2196)。本文第 1.1 节「夏普比是信息比率的特例、信息比率是更一般的度量」的说法依据此文。

### [3] Karlin & Rubin (1956)

Karlin, Samuel, and Herman Rubin. “Distributions Possessing a Monotone Likelihood Ratio.” *Journal of the American Statistical Association*, 1956, 51(276): 637–643. DOI: [10.1080/01621459.1956.10501355](https://doi.org/10.1080/01621459.1956.10501355)。单侧 UMP 阈值检验与「水平由边界决定」的依据；UMP 与最不利配置的系统论述另见 Lehmann & Romano, *Testing Statistical Hypotheses*（3rd ed., Springer, 2005）第 3 章。
