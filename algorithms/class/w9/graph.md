# 图1：逻辑结构、存储、遍历

第 6.1–6.2 节　·　[图2　最小生成树、最短路径、AOV 网和 AOE 网](./graph2.md)

[基本术语](#一图的逻辑结构) · [路径与回路](#3路径回路和子图) · [连通性](#4连通图与强连通图) · [生成树](#5生成树和生成森林) · [DFS 与 BFS](#二图的遍历) · [存储结构](#三图的存储结构及实现)

**课堂代码**　[邻接矩阵 AMGraph](#class-matrix) · [邻接表 LGraph](#class-list) · [手算顺序与复杂度](#class-cost)

## 一、图的逻辑结构

### 1、图、顶点和边

**图**由**顶点的有穷非空集合**和**这些顶点之间的边的集合**组成，通常表示为 **G = (V, E)**。V 是顶点集，E 是边集。记顶点数为 n，边数（弧数）为 e。

- 线性表可以是空表，树可以是空树。本章约定图至少有一个顶点，**可以没有边**。
- 线性结构中，元素之间有前驱和后继关系。树结构中，结点之间有双亲和孩子的层次关系。图结构中，任意两个顶点之间都可能有关系，用**邻接**描述。

| 术语 | 定义 |
| --- | --- |
| 无向边、无向图 | 顶点 u 和 v 之间没有方向的边称为无向边，记为 (u, v)，与 (v, u) 表示同一条边。**所有边均为无向边**的图称为无向图。 |
| 有向边、有向图 | 从 u 指向 v 的边称为有向边，也称**弧**，记为 ⟨u, v⟩。u 是**弧尾（起点）**，v 是**弧头（终点）**。所有边均为有向边的图称为有向图。 |
| 简单图 | **没有顶点到自身的边**（自环），且**同一条边不重复出现**（无重边）的图。违反任一条件就是非简单图。 |
| 无向完全图 | 在无向简单图中，**任意两个不同顶点之间都有一条边**。共有 **n(n−1)/2** 条边，每个顶点的度为 n−1。 |
| 有向完全图 | 在有向简单图中，**任意两个不同顶点之间都有方向相反的两条弧**。共有 **n(n−1)** 条弧，每个顶点的入度和出度均为 n−1。 |
| 稀疏图、稠密图 | 相对于相同顶点数下可能有的边数，边很少的图称为稀疏图，边很多的图称为稠密图。 |

本章除七桥问题等特别说明外，讨论简单图。⟨u, v⟩ 和 ⟨v, u⟩ 方向相反，可以同时出现在有向简单图中。数无向完全图的边时，每个顶点都能连到另外 n−1 个顶点，每条边数了两次，所以要除以 2。

### 2、邻接、依附和度

**邻接**说的是顶点与顶点的关系，**依附**说的是边与端点的关系。

- 无向图中，若 (u, v) ∈ E，则 u 和 v **互为邻接点**，边 (u, v) **依附于** u 和 v。
- 有向图中，若 ⟨u, v⟩ ∈ E，则 u **邻接到** v，v **邻接自** u，弧 ⟨u, v⟩ 依附于 u 和 v。按课件约定，找 u 的邻接点就沿 u 的出弧找。

| 量 | 定义 | 对所有顶点求和（握手定理） |
| --- | --- | --- |
| 无向图的度 TD(v) | 依附于顶点 v 的边数 | ∑ TD(v) = 2e |
| 有向图的入度 ID(v) | 以 v 为**弧头**的弧数 | ∑ ID(v) = e |
| 有向图的出度 OD(v) | 以 v 为**弧尾**的弧数 | ∑ OD(v) = e |
| 有向图的总度 TD(v) | ID(v) + OD(v) | ∑ TD(v) = 2e |

每条无向边给两个端点各贡献 1 度。每条弧给弧尾贡献 1 个出度，给弧头贡献 1 个入度。因此无向图中**奇度顶点的个数一定是偶数**。度为 0 的顶点称为**孤立顶点**。

**权**是赋给边的、有实际意义的数值，如距离、费用或时间。边上带权的图称为**网（网图、带权图）**。哈夫曼树中给定的权通常在叶子结点上，网图中的权在边上。

### 3、路径、回路和子图

**路径**　设 G = (V, E)。从顶点 p 到顶点 q 的路径是一个顶点序列 (p = v₀, v₁, …, vₘ = q)，其中对**每一个** 1 ≤ j ≤ m，都满足以下相邻条件。

- 无向图中，(vⱼ₋₁, vⱼ) ∈ E。
- 有向图中，⟨vⱼ₋₁, vⱼ⟩ ∈ E，即每一步都要**顺着弧的方向**走。

| 术语 | 定义 |
| --- | --- |
| 路径长度 | 非带权图中为路径上的**边数** m，带权图中为路径上**各边的权值之和**。 |
| 简单路径 | 顶点序列中**没有顶点重复出现**的路径。 |
| 回路（环） | 至少经过一条边，且**第一个顶点和最后一个顶点相同**的路径。 |
| 简单回路（简单环） | **除首尾顶点相同外**，没有顶点重复出现的回路。 |
| 子图 | 设 G = (V, E)，G′ = (V′, E′)。若 **V′ ⊆ V 且 E′ ⊆ E**，则称 G′ 是 G 的子图。E′ 中每条边的两个端点都要在 V′ 中。 |

课件第 17–19 页中，v₀ → v₃ 和 v₀ → v₁ → v₂ → v₃ 的边数分别为 1 和 3，带权长度却分别为 8 和 7。同一对顶点之间可以有多条路径，边数最少和权值和最小可能选出不同的路径。

### 4、连通图与强连通图

| 概念 | 无向图 | 有向图 |
| --- | --- | --- |
| 两个不同顶点 | 若 u 和 v 之间**有路径**，则称它们连通。 | 从 u 到 v 有有向路径，称 u 可达 v。若 u 到 v、v 到 u **均有有向路径**，则两点互相可达。 |
| 整张图 | **连通图**是**任意两个不同顶点都连通**的无向图。 | **强连通图**是**任意一对不同顶点都互相可达**的有向图。 |
| 分量 | 无向图的**极大连通子图**称为**连通分量**。 | 有向图的**极大强连通子图**称为**强连通分量**。 |

**极大**按包含关系理解。一个分量包含能一起保持连通（或强连通）的全部顶点，以及原图中**两端都在这些顶点内的所有边（弧）**。继续扩大就无法保持相应的连通性。不同分量的顶点集互不相交，合起来恰好是 V。

- 一个连通图只有一个连通分量。非连通图有多个连通分量，一个孤立顶点也单独构成一个分量。分量的大小可以不同。类似地，强连通图只有一个强连通分量，非强连通图有多个强连通分量。
- 课件第 25 页中，v₀ → v₂ → v₃ → v₀ 构成环，另有 v₀ → v₁。虽然从 v₀ 出发能访问所有顶点，但 v₁ 走不回来。两个强连通分量的顶点集分别为 **{v₀, v₂, v₃}** 和 **{v₁}**。

<img width="501" height="274" alt="屏幕截图 2026-11-16 205052" src="https://github.com/user-attachments/assets/6c0aa892-8505-4616-a2d8-ddacbdb1388b" />

### 5、生成树和生成森林

**生成树**　设 G 是有 n 个顶点的**无向连通图**。包含 G 中**全部顶点**的一个**极小连通子图**称为 G 的一棵生成树。

**极小**指保留全部顶点时，删掉其中**任意一条边**都会使图不连通。若有环，就能删掉环上一条边，靠环的另一段保持连通，所以生成树无环。反过来，连通无环图删去任意一条边后，两端失去联系，否则原图就有环。

<img width="973" height="456" alt="39552a3fbf8928c5d6a29f006e41f933" src="https://github.com/user-attachments/assets/cc91e4f6-10c9-4188-b3a0-5a7b71515d6f" />

**为什么恰好有 n−1 条边？** 先放好 n 个孤立顶点，把树的边一条条加回去。由于树无环，每条边都连接两个不同的连通分量，分量数恰好减 1。从 n 个分量变成 1 个，正好加 n−1 条边。

- 少于 n−1 条边，一定无法连通全部顶点。往树中再加一条原图中未选的边，它和树中两端之间的唯一路径构成一个环。
- 判定生成树要同时看**包含全部顶点、连通、恰有 n−1 条边**。只看边数会误判，例如一个三角形加一个孤立点，有 4 个顶点、3 条边，却不连通。
- **生成森林**　对非连通无向图的**每个连通分量各取一棵生成树**，这些生成树合起来就构成该图的生成森林。若有 c 个分量，共有 n−c 条边。
- **最小生成树**　无向连通网的所有生成树中，**各边权值之和最小**的生成树。它可能有多棵。“极小”要求删边就断开，“最小”比较的是总代价。

### 6、哥尼斯堡七桥问题（课件第 2–3 页）

把陆地抽象成顶点、桥抽象成边。**欧拉通路**是一条经过图中**每一条边恰好一次**的通路，允许重复经过顶点。首尾顶点相同的欧拉通路称为**欧拉回路**。

对有边的无向图，先检查**所有非零度顶点是否属于同一个连通分量**。若分属不同分量，就无法一次走完所有边。满足连通条件后，再数奇度顶点。

| 奇度顶点数 | 能否一笔走完所有边 |
| --- | --- |
| 0 | 存在欧拉回路，可以从任一非零度顶点出发并回到原点。 |
| 2 | 存在**开放的欧拉通路**，必须从一个奇度顶点出发，到另一个结束，无法回到原点。 |
| 大于 2 | 不存在欧拉通路。 |

每经过一个中间顶点，都要用一条边进入、另一条边离开。只有起点和终点不同的时候，这两个端点各有一次进出无法配对。七桥图四个顶点的度为 5、3、3、3，故无法一笔走完。**第 3 页第 2 条中的“欧拉回路”应为“欧拉通路”。**

### 7、图的抽象数据类型（ADT Graph）

数据部分由顶点的有穷非空集合和边集构成。基本操作随应用而定，课件第 28–30 页给出以下四个操作。

| 操作 | 前置条件与输入 | 功能、输出和后置条件 |
| --- | --- | --- |
| `InitGraph` | 图尚未建立，无输入 | 初始化图的存储结构，得到空的初始状态，无输出。 |
| `DestroyGraph` | 图已存在，无输入 | 销毁图，释放占用的存储空间，无输出。 |
| `DFSTraverse(v)` | 图已存在，给定起点 v | 从 v 出发深度优先遍历，输出访问次序，图本身保持不变。 |
| `BFSTraverse(v)` | 图已存在，给定起点 v | 从 v 出发广度优先遍历，输出访问次序，图本身保持不变。 |

## 二、图的遍历

**图的遍历**是从图中某一顶点出发，按一定的次序对图中**所有顶点访问一次且仅访问一次**的过程。访问可以是对顶点的各种处理，这里简化为输出顶点的数据。输出结果是顶点的一个线性排列。

1. **从哪里开始？** 顶点没有固定的先后次序。按题目指定的起点和邻接点顺序走。课件常从编号小的顶点开始。
2. **有回路怎么办？** 用 `visited` 数组标记已经访问的顶点，初值全为 false。
3. **下一步选谁？** DFS 优先深入，BFS 逐层访问。起点或邻接点的枚举顺序改变，遍历序列可能改变。
4. **从起点到不了所有顶点怎么办？** 一次搜索只覆盖从起点可达的部分。依次检查所有顶点，每遇到一个未访问的顶点就再启动一次搜索，期间共用同一份 `visited`。

### 1、深度优先遍历（DFS）

先访问顶点 v 并标记，再从 v **尚未访问的邻接点**中选一个 w，从 w 出发递归地进行深度优先遍历。遇到没有未访问邻接点的顶点就**回退**，继续检查上一个顶点余下的邻接点，直到从起点可达的所有顶点都已访问。

```text
DFS(v)
    访问 v，置 visited[v] = true
    依次取 v 的每个邻接点 w
        若 visited[w] 为 false
            DFS(w)
```

递归用的是**栈**。进入函数时访问并入栈，所有邻接点都处理完时才返回并出栈。返回父顶点时，接着查找下一个邻接点。

### 2、广度优先遍历（BFS）

先访问顶点 v，再依次访问 v 的各个未访问的邻接点。随后按这些顶点被访问的先后次序，依次访问它们尚未访问的邻接点，直到从起点可达的所有顶点都已访问。用**先进先出的队列**保证先访问的顶点先扩展。

```text
BFS(v)
    初始化空队列 Q
    访问 v，置 visited[v] = true，将 v 入队
    当 Q 非空时
        取出队头 u
        依次取 u 的每个邻接点 w
            若 visited[w] 为 false
                访问 w，置 visited[w] = true，将 w 入队
```

**入队时就标记**。若两个顶点都能到达 w，等 w 出队才标记就可能让它重复入队。把起点记作第 0 层，从起点到第 k 层顶点最少经过 k 条边，所以可以用 BFS 求无权图的单源最短路径。

### 3、手算遍历序列（课件第 36–46 页）

从 v₁ 出发，按编号从小到大选邻接点。省略字母 v，无向边为 (1,2)、(1,3)、(2,4)、(2,5)、(4,5)、(4,8)、(3,6)、(3,7)、(6,7)。

| 题目问什么 | 对应的序列 |
| --- | --- |
| DFS 访问序列、递归入栈序列 | 1 → 2 → 4 → 5 → 8 → 3 → 6 → 7 |
| DFS 递归出栈序列 | 5 → 8 → 4 → 2 → 7 → 6 → 3 → 1 |
| BFS 访问序列、入队序列、出队序列 | 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 |

- DFS 走到 5 时，2 和 4 都访问过了，所以 5 出栈。回到 4，发现还有 8，访问完 8 才能让 4 出栈。
- BFS 依次处理完 1、2、3、4 后，队列从队头到队尾依次为 `[2,3]`、`[3,4,5]`、`[4,5,6,7]`、`[5,6,7,8]`。4 看到 5 时，5 已经入队。

### 4、遍历整张图与求连通分量

老师把一次完整遍历拆成两层。`printDFS()` 和 `printBFS()` 只初始化一次 `visited`，再依次找未访问的起点。每次调用辅助函数都共用这个数组，直到所有顶点都访问完。换起点时如果把数组清空，就会重复访问。

<details markdown="1">
<summary>课件对照 · 遍历整张图的外层循环</summary>

```cpp
// 完整遍历开始前，统一将 visited 置为 false
for (int i = 0; i < vertexNum; i++) {
    if (!visited[i]) {
        DFSTraverse(i);  // 也可以换成 BFSTraverse(i)
    }
}
```

</details>

无向图中，外层每启动一次搜索，恰好得到一个连通分量。保留每次**首次发现新顶点**所走的边，就得到这个分量的一棵生成树。有向图中一次搜索得到的是从起点可达的顶点，求强连通分量还要考虑反向可达性。

## 三、图的存储结构及实现

图中顶点的关系是多对多的。只靠顶点在存储空间中的先后位置，无法表示任意两个顶点之间的关系。所以要分别考虑**顶点信息怎么存**和**边怎么存**。

**怎么读下面的代码**　每节先放课堂版，再放课件对照版。课堂版保留老师的 `VecList` 和 `LinkQueue` 接口，接在对应源文件的这两个类之后使用。默认顶点名互异，边的两端已经建好。下面只列构造、析构、加边和遍历，第二个构造函数复用第一个的初始化，并补上了下标检查和 `visited` 的释放。

### 1、邻接矩阵（数组表示法）

**邻接矩阵存储法**用**一维数组** `vertex` 存储顶点信息，用一个 **n × n 的二维数组** `arc` 存储顶点之间的邻接关系。行下标 i 表示出发点，列下标 j 表示到达点。

| 情形 | 非带权简单图 | 网图（课件第 58 页） |
| --- | --- | --- |
| i ≠ j 且有边 i → j | 1 | 边权 w(i, j) |
| i ≠ j 且无边 i → j | 0 | ∞ |
| i = j | 0 | 0 |

- **无向图**的邻接矩阵关于主对角线对称。每输入一条无向边 (i, j)，同时填 `arc[i][j]` 和 `arc[j][i]`。在 0/1 矩阵中，第 i 行或第 i 列的和就是顶点 i 的度，全部元素之和为 2e。
- **有向图**中，每输入一条弧 ⟨i, j⟩，只填 `arc[i][j]`。在 0/1 矩阵中，**行求和得出度，列求和得入度**，全部元素之和为 e。有向图的邻接矩阵也可能对称，例如有向完全图。
- **判断是否有边**只查一个位置。**求所有邻接点**则扫描一整行，记录有边的列下标。网图求度要数边，排除对角线和 ∞，权为 0 的边也算一条边。

课件第 54–58 页的有向图和网图，顶点顺序均为 v₀、v₁、v₂、v₃。去掉权值就得到左边的矩阵。

| 出发点 | 0/1 矩阵的一行 | 带权矩阵的一行 | 出度 | 入度 |
| --- | --- | --- | --- | --- |
| v₀ | 0　1　1　0 | 0　2　5　∞ | 2 | 1 |
| v₁ | 0　0　0　0 | ∞　0　∞　∞ | 0 | 1 |
| v₂ | 0　0　0　1 | ∞　∞　0　8 | 1 | 1 |
| v₃ | 1　0　0　0 | 7　∞　∞　0 | 1 | 1 |

例如 v₀ 的出边为 v₀ → v₁ 和 v₀ → v₂，入边为 v₃ → v₀。所以出度为 2、入度为 1。行里的 2 和 5 是两条边的权值。

<a name="class-matrix"></a>

**课堂版 · 邻接矩阵**　`AMGraph<char> g(arr, n, true)` 建有向图，省略最后一个参数就建无向图。`arr` 里存的是顶点名，`g.addEdge('A', 'C')` 先用 `locateEle` 把顶点名换成下标。无向边要写两个对称位置，`numEdge` 只加 1。

<details markdown="1">
<summary>课堂 C++ · AMGraph 两种构造、addEdge、DFS 和 BFS</summary>

对应 `AMGraph_DSA_261112_1630.cpp`。传 `Edge<T>** eArr` 时，`eArr[i]` 是第 i 条边的指针。矩阵先全部置 0，再逐条调用 `addEdge`。DFS 递归扫描行，BFS 队列里存下标，入队时就标记。

```cpp
template <class T>
struct Edge {
    T start;
    T end;
};

template <class T>
class AMGraph {
private:
    int numVer, numEdge;
    VecList<T> verList;
    int** adjMatrix;
    bool directed;

    void printBFShelp(int vInd, bool* visited) {
        LinkQueue<int> q;
        q.enQueue(vInd);
        visited[vInd] = true;
        cout << verList.getEleAtPos(vInd) << " ";
        while (!q.isEmpty()) {
            int ind = q.deQueue();
            for (int j = 0; j < numVer; j++) {
                if (adjMatrix[ind][j] == 0) continue;
                if (visited[j]) continue;
                q.enQueue(j);
                visited[j] = true;
                cout << verList.getEleAtPos(j) << " ";
            }
        }
    }

    void printDFShelp(int vInd, bool* visited) {
        visited[vInd] = true;
        cout << verList.getEleAtPos(vInd) << " ";
        for (int j = 0; j < numVer; j++) {
            if (adjMatrix[vInd][j] == 0) continue;
            if (visited[j]) continue;
            printDFShelp(j, visited);
        }
    }

public:
    AMGraph(T* arr, int n, bool dir = false) {
        numVer = n;
        numEdge = 0;
        directed = dir;
        for (int i = 0; i < n; i++) {
            verList.insertLast(arr[i]);
        }
        adjMatrix = new int*[n];
        for (int i = 0; i < n; i++) {
            adjMatrix[i] = new int[n];
            for (int j = 0; j < n; j++) {
                adjMatrix[i][j] = 0;
            }
        }
    }

    AMGraph(T* arr, int n, Edge<T>** eArr, int e, bool dir = false)
        : AMGraph(arr, n, dir) {
        for (int i = 0; i < e; i++) {
            addEdge(eArr[i]->start, eArr[i]->end);
        }
    }

    ~AMGraph() {
        for (int i = 0; i < numVer; i++) {
            delete[] adjMatrix[i];
        }
        delete[] adjMatrix;
    }

    void addEdge(Edge<T> e) {
        addEdge(e.start, e.end);
    }

    void addEdge(T st, T en) {
        int sInd = verList.locateEle(st);
        int eInd = verList.locateEle(en);
        if (sInd == -1 || eInd == -1) return;
        if (adjMatrix[sInd][eInd] != 0) return;
        adjMatrix[sInd][eInd] = 1;
        numEdge++;
        if (directed) return;
        adjMatrix[eInd][sInd] = 1;
    }

    void printBFS() {
        bool* visited = new bool[numVer];
        for (int i = 0; i < numVer; i++) {
            visited[i] = false;
        }
        for (int i = 0; i < numVer; i++) {
            if (!visited[i]) printBFShelp(i, visited);
        }
        delete[] visited;
        cout << endl;
    }

    void printDFS() {
        bool* visited = new bool[numVer];
        for (int i = 0; i < numVer; i++) {
            visited[i] = false;
        }
        for (int i = 0; i < numVer; i++) {
            if (!visited[i]) printDFShelp(i, visited);
        }
        delete[] visited;
        cout << endl;
    }
};
```

</details>

<details markdown="1">
<summary>课件对照 C++ · 邻接矩阵构造无向图、DFS 和 BFS（第 59–63 页）</summary>

两个课件对照版均假定已包含 `<iostream>` 和 `<queue>`，使用 `using namespace std;`。输入合法，顶点数不超过 100，顶点下标从 0 开始。连续做两次完整遍历时，要在两次之间清空 `visited`。

```cpp
template <class T>
struct MGraph {
    static const int MaxSize = 100;
    T vertex[MaxSize];
    int arc[MaxSize][MaxSize] = {};
    bool visited[MaxSize] = {};
    int vertexNum, arcNum;

    MGraph(const T a[], int n, int e) {
        vertexNum = n;
        arcNum = e;
        for (int i = 0; i < n; i++) vertex[i] = a[i];
        for (int k = 0; k < e; k++) {
            int i, j;
            cin >> i >> j;
            arc[i][j] = 1;
            arc[j][i] = 1;
        }
    }

    void DFSTraverse(int v) {
        visited[v] = true;
        cout << vertex[v] << " ";
        for (int j = 0; j < vertexNum; j++) {
            if (arc[v][j] == 1 && !visited[j]) {
                DFSTraverse(j);
            }
        }
    }

    void BFSTraverse(int start) {
        queue<int> q;
        visited[start] = true;
        cout << vertex[start] << " ";
        q.push(start);
        while (!q.empty()) {
            int v = q.front();
            q.pop();
            for (int j = 0; j < vertexNum; j++) {
                if (arc[v][j] == 1 && !visited[j]) {
                    visited[j] = true;
                    cout << vertex[j] << " ";
                    q.push(j);
                }
            }
        }
    }
};
```

</details>

### 2、邻接表

**邻接表**由**顶点表和边表**组成。对每个顶点 v，把它的所有邻接点用单链表串起来，形成 v 的**边表**（有向图中称为**出边表**）。将每个顶点的信息和相应边表的头指针存入一个一维数组，构成**顶点表**。

| 结点 | 域 | 含义 |
| --- | --- | --- |
| 顶点表结点 | `vertex`、`firstedge` | 顶点数据、指向第一条边的指针。空表的指针为 `nullptr`。 |
| 边表结点 | `adjvex`、`next` | 邻接点在顶点表中的**下标**、指向下一条边的指针。网图再加一个权值域。 |

- **无向图**的边 (i, j) 在 i 的边表中存 j，在 j 的边表中存 i。共有 **n 个顶点表结点、2e 个边表结点**。i 的边表长度等于它的度。
- **有向图**的弧 ⟨i, j⟩ 只在 i 的出边表中存 j。共有 **n 个顶点表结点、e 个边表结点**。i 的出边表长度等于它的出度。求 i 的入度要遍历所有出边表，统计 `adjvex == i` 的结点个数。
- 判断 i 到 j 是否有边，沿 i 的边表找 j。求 i 的所有邻接点，依次读出整条链上的 `adjvex`。
- **逆邻接表**按弧头组织有向图的边。对弧 ⟨i, j⟩，在 j 的**入边表**里存弧尾 i，这样表长直接给出入度。

**无向图例题（第 50、67 页）**　把邻接矩阵中每一行的 1 所在的列下标依次取出，就得到该顶点的一种边表排列。四条无向边在边表中共占 8 个结点，度数和也为 8。

| 顶点 | 0/1 矩阵的一行 | 边表中的下标 | 度 |
| --- | --- | --- | --- |
| v₀ | 0　1　0　1 | 1 → 3 | 2 |
| v₁ | 1　0　1　1 | 0 → 2 → 3 | 3 |
| v₂ | 0　1　0　0 | 1 | 1 |
| v₃ | 1　1　0　0 | 0 → 1 | 2 |

**有向网例题（第 58、73 页）**　把前面的带权矩阵改成邻接表，每个二元组按 **(邻接点下标, 权值)** 书写。

| 顶点 | 出边表 | 逆邻接表中的入边表 |
| --- | --- | --- |
| v₀ | (1, 2) → (2, 5) | (3, 7) |
| v₁ | 空 | (0, 2) |
| v₂ | (3, 8) | (0, 5) |
| v₃ | (0, 7) | (2, 8) |

**头插法建表**时，先存入所有顶点，并把各 `firstedge` 置空。每读入一条弧 ⟨i, j⟩，新建邻接点为 j 的结点 s，先让 s 指向原表头，再让 i 的头指针指向 s。若依次输入 0 → 1、0 → 2，最终 0 的表中先是 2、再是 1。手算 DFS、BFS 时要按**建好后的链表顺序**访问。

<a name="class-list"></a>

**课堂版 · 同时保存出邻点和入邻点**　`verList` 存顶点指针，每个顶点的 `outs` 和 `ins` 各指向一个顺序表。插入弧 u → v 时，在 u 的 `outs` 末尾加 v，在 v 的 `ins` 末尾加 u。遍历有向图时只沿 `outs` 走。

| 依次加入 0 → 1、0 → 2 | 顶点 0 的邻接点顺序 | 从 0 开始的 BFS |
| --- | --- | --- |
| 课件用 `firstedge` 头插 | 2，1 | 0 → 2 → 1 |
| 老师用 `outs->insertLast` 尾插 | 1，2 | 0 → 1 → 2 |
| 矩阵按列下标递增扫描 | 1，2 | 0 → 1 → 2 |

<details markdown="1">
<summary>课堂 C++ · LGraph 两种构造、addVertex、addEdge、DFS 和 BFS</summary>

对应 `LGraphDemo_DSA_261119_1420.cpp`。`addVertex` 新建顶点和两个空表。沿 `outs` 找到的是邻点指针，要查回顶点下标，才能访问 `visited`。BFS 用 `findIndex(eNode->data)`，DFS 用 `verList.locateEle(eNode)`。

```cpp
template <class T>
struct Edge {
    T start;
    T end;
};

template <class T>
struct graphNode {
    T data;
    VecList<graphNode<T>*>* ins;   // 指向当前顶点的邻点
    VecList<graphNode<T>*>* outs;  // 当前顶点指向的邻点
};

template <class T>
class LGraph {
private:
    int numVer;
    VecList<graphNode<T>*> verList;
    bool directed;

    int findIndex(T x) {
        for (int i = 0; i < numVer; i++) {
            if (verList.getEleAtPos(i)->data == x)
                return i;
        }
        return -1;
    }

    void BFShelper(int st, bool* visited) {
        LinkQueue<int> q;
        visited[st] = true;
        cout << verList.getEleAtPos(st)->data << " ";
        q.enQueue(st);
        while (!q.isEmpty()) {
            int sInd = q.deQueue();
            graphNode<T>* sNode = verList.getEleAtPos(sInd);
            for (int i = 0; i < sNode->outs->getLength(); i++) {
                graphNode<T>* eNode = sNode->outs->getEleAtPos(i);
                int eInd = findIndex(eNode->data);
                if (visited[eInd]) continue;
                cout << eNode->data << " ";
                visited[eInd] = true;
                q.enQueue(eInd);
            }
        }
    }

    void DFShelper(int st, bool* visited) {
        visited[st] = true;
        cout << verList.getEleAtPos(st)->data << " ";
        graphNode<T>* sNode = verList.getEleAtPos(st);
        for (int i = 0; i < sNode->outs->getLength(); i++) {
            graphNode<T>* eNode = sNode->outs->getEleAtPos(i);
            int eInd = verList.locateEle(eNode);
            if (visited[eInd]) continue;
            DFShelper(eInd, visited);
        }
    }

public:
    LGraph(T* arr, int n, bool dir = false) {
        numVer = 0;
        directed = dir;
        for (int i = 0; i < n; i++) {
            addVertex(arr[i]);
        }
    }

    LGraph(T* arr, int n, Edge<T>** eArr, int e, bool dir = false)
        : LGraph(arr, n, dir) {
        for (int i = 0; i < e; i++) {
            addEdge(eArr[i]->start, eArr[i]->end);
        }
    }

    ~LGraph() {
        for (int i = 0; i < numVer; i++) {
            graphNode<T>* delNode = verList.getEleAtPos(i);
            delete delNode->ins;
            delete delNode->outs;
            delete delNode;
        }
    }

    void addVertex(T x) {
        numVer++;
        graphNode<T>* newNode = new graphNode<T>;
        newNode->data = x;
        newNode->ins = new VecList<graphNode<T>*>;
        newNode->outs = new VecList<graphNode<T>*>;
        verList.insertLast(newNode);
    }

    void addEdge(Edge<T> e) {
        addEdge(e.start, e.end);
    }

    void addEdge(T st, T en) {
        int sInd = findIndex(st);
        int eInd = findIndex(en);
        if (sInd == -1 || eInd == -1) return;
        graphNode<T>* sNode = verList.getEleAtPos(sInd);
        graphNode<T>* eNode = verList.getEleAtPos(eInd);
        if (sNode->outs->locateEle(eNode) != -1) return;
        sNode->outs->insertLast(eNode);
        eNode->ins->insertLast(sNode);
        if (directed) return;
        eNode->outs->insertLast(sNode);
        sNode->ins->insertLast(eNode);
    }

    void printBFS() {
        bool* visited = new bool[numVer];
        for (int i = 0; i < numVer; i++) {
            visited[i] = false;
        }
        for (int i = 0; i < numVer; i++) {
            if (!visited[i]) BFShelper(i, visited);
        }
        delete[] visited;
        cout << endl;
    }

    void printDFS() {
        bool* visited = new bool[numVer];
        for (int i = 0; i < numVer; i++) {
            visited[i] = false;
        }
        for (int i = 0; i < numVer; i++) {
            if (!visited[i]) DFShelper(i, visited);
        }
        delete[] visited;
        cout << endl;
    }
};
```

</details>

<details markdown="1">
<summary>课件对照 C++ · 邻接表头插构造有向图、DFS 和 BFS（第 74–79 页）</summary>

下面沿用 `<iostream>`、`<queue>` 和 `using namespace std;`。与矩阵版相比，找邻接点的操作变成了沿 `firstedge` 和 `next` 走链表。

```cpp
struct ArcNode {
    int adjvex;
    ArcNode* next;
};

template <class T>
struct VertexNode {
    T vertex;
    ArcNode* firstedge = nullptr;
};

template <class T>
struct ALGraph {
    static const int MaxSize = 100;
    VertexNode<T> adjlist[MaxSize];
    bool visited[MaxSize] = {};
    int vertexNum, arcNum;

    ALGraph(const T a[], int n, int e) {
        vertexNum = n;
        arcNum = e;
        for (int i = 0; i < n; i++) adjlist[i].vertex = a[i];
        for (int k = 0; k < e; k++) {
            int i, j;
            cin >> i >> j;
            ArcNode* s = new ArcNode;
            s->adjvex = j;
            s->next = adjlist[i].firstedge;
            adjlist[i].firstedge = s;
        }
    }

    void DFSTraverse(int v) {
        visited[v] = true;
        cout << adjlist[v].vertex << " ";
        ArcNode* p = adjlist[v].firstedge;
        while (p != nullptr) {
            int j = p->adjvex;
            if (!visited[j]) DFSTraverse(j);
            p = p->next;
        }
    }

    void BFSTraverse(int start) {
        queue<int> q;
        visited[start] = true;
        cout << adjlist[start].vertex << " ";
        q.push(start);
        while (!q.empty()) {
            int v = q.front();
            q.pop();
            ArcNode* p = adjlist[v].firstedge;
            while (p != nullptr) {
                int j = p->adjvex;
                if (!visited[j]) {
                    visited[j] = true;
                    cout << adjlist[j].vertex << " ";
                    q.push(j);
                }
                p = p->next;
            }
        }
    }

    // 每个边表结点由所属图负责释放
    ~ALGraph() {
        for (int i = 0; i < vertexNum; i++) {
            ArcNode* p = adjlist[i].firstedge;
            while (p != nullptr) {
                ArcNode* next = p->next;
                delete p;
                p = next;
            }
        }
    }

    ALGraph(const ALGraph&) = delete;
    ALGraph& operator=(const ALGraph&) = delete;
};
```

</details>

### 3、十字链表和邻接多重表（课件第 80–84 页）

**十字链表**是**有向图**的一种链式存储结构，将**邻接表和逆邻接表合二为一**。每条弧只设一个弧结点，它同时链入**弧尾的出边表**和**弧头的入边表**，从而能从同一个顶点方便地查入弧和出弧。

| 结点 | 域 | 含义 |
| --- | --- | --- |
| 顶点结点 | `vertex`、`firstin`、`firstout` | 顶点信息、第一条入弧、第一条出弧 |
| 弧结点 | `tailvex`、`headvex` | 弧尾、弧头在顶点表中的下标 |
| 弧结点 | `headlink` | 指向下一条**弧头相同**的弧，沿它查入边 |
| 弧结点 | `taillink` | 指向下一条**弧尾相同**的弧，沿它查出边 |

例如 ⟨0, 1⟩ 与 ⟨0, 2⟩ 弧尾相同，用 `taillink` 串起来。⟨0, 1⟩ 与 ⟨3, 1⟩ 弧头相同，用 `headlink` 串起来。

**邻接多重表**是**无向图**的一种链式存储结构。每条无向边**只设一个边结点**，同时链入它所依附的**两个端点各自的边表**。两个端点访问的是同一个边结点，便于统一标记、修改或删除这条边。

| 结点 | 域 | 含义 |
| --- | --- | --- |
| 顶点结点 | `vertex`、`firstedge` | 顶点信息、指向依附于该顶点的第一条边的指针 |
| 边结点 | `ivex`、`jvex` | 两个端点在顶点表中的下标 |
| 边结点 | `ilink`、`jlink` | 分别指向依附于 `ivex`、`jvex` 的下一条边 |

沿顶点 v 的边表走，每到一条边都要重新看 v 在哪一端。若 `v == ivex` 就走 `ilink`，若 `v == jvex` 就走 `jlink`。

### 4、存储结构对比（课件第 85 页）

下表令 d 表示顶点 i 的边表长度，即无向图中的度或有向图中的出度。按顶点下标操作，普通邻接表未额外保存入度。

| 比较项 | 邻接矩阵 | 邻接表 |
| --- | --- | --- |
| 存储空间 | O(n²) | O(n + e) |
| 建图时间 | O(n² + e)，简单图中为 O(n²) | 头插法 O(n + e) |
| 判断 i 到 j 是否有边 | O(1) | 最坏 O(1 + d) |
| 枚举 i 的所有邻接点 | 扫描一行，O(n) | 扫描一条边表，O(1 + d) |
| 求一个顶点的入度 | 扫描一列，O(n) | 扫描所有出边表，O(n + e) |
| 完整 DFS 或 BFS 时间 | **O(n²)** | **O(n + e)** |
| 适用范围 | 稠密图、频繁查两点间的边 | 稀疏图、频繁枚举邻接点 |
| 顶点次序和存储约定固定后 | 唯一 | 一般不唯一，边表中的结点次序可变 |

**遍历的时间怎么算？** 每个顶点只访问一次，但每次都要找它的邻接点。邻接矩阵共扫描 n 行，每行 n 项。邻接表共扫描 n 个表头和 e 个（有向）或 2e 个（无向）边表结点。两种存储下，`visited` 加递归栈或队列的辅助空间最坏均为 **O(n)**。

<a name="class-cost"></a>

**读代码算复杂度时，先看怎样取得下标。** 上表的邻接表直接存 `adjvex`，老师的 `LGraph` 多了一步查找。

| 课堂代码 | 计算依据 | 时间 |
| --- | --- | --- |
| `AMGraph` 建图 | 初始化 n² 个位置，每条边按顶点名顺序查找两次 | 最坏 O(n² + ne) |
| `AMGraph` 完整 DFS 或 BFS | 已知下标，访问每个顶点时扫描整行 | O(n²) |
| `LGraph` 求某点的入度、出度 | 已知顶点指针，读 `ins`、`outs` 的 `getLength()` | O(1) |
| `LGraph` 完整 DFS 或 BFS | 每个出邻点都要在 `verList` 里顺序查一次，单次最坏 O(n) | 最坏 O(n + ne) |

老师的有向图里，`outs` 共存 e 个邻点指针，`ins` 也存 e 个。无向图把两个方向都存下，所以各有 2e 个。这里数的是**指针条目**，课件普通邻接表数的是**边表结点**。如果在 `graphNode` 里再存自己的下标并在顶点变动时维护它，遍历时可以直接取下标，时间就回到 O(n + e)。
