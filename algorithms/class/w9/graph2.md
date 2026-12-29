# 图2：最小生成树、最短路径算法、AOV 网和 AOE 网

第 6.3–6.5 节　·　[图1　逻辑结构、存储、遍历](./graph.md)

记 n 为顶点数，e 为边数。先看题目要求优化的量。

| 问题 | 要求 |
| --- | --- |
| [最小生成树](#一最小生成树) | 用 n−1 条边连接所有顶点，使**所选边的总权值最小**。 |
| [最短路径](#二最短路径算法) | 在给定起点和终点之间，找一条**路径长度最小**的路径。 |
| [AOV 网与拓扑排序](#1aov-网和拓扑排序) | 排列全部顶点，使**每一项先后约束**都得到满足。 |
| [AOE 网与关键路径](#2aoe-网和关键路径) | 在允许并行的工程中，找出**决定最短工期的最长路径**。 |

**代码直达**　[Prim](#code-prim) · [Kruskal](#code-kruskal) · [Dijkstra](#code-dijkstra) · [Floyd](#code-floyd) · [拓扑排序](#code-topo) · [关键路径](#code-aoe) · [强化题](#code-practice)

**课堂版**按老师的源文件整理，保留原来的函数名、变量名和主要循环。在对应源文件的 `AMGraph<T>` 类里，用下文代码替换 `public` 区域的同名函数。课堂源码中长度运行时才确定的局部数组，下面改用 `vector`，文件开头补上 `#include <vector>`，沿用 `using namespace std;`。省略了逐轮打印图的语句，补了越界检查和内存释放。若编译整份老师源码，其他函数中仍有变长数组，可以用 `g++ -std=gnu++11`。

| 先找哪份代码 | 对应文件 | 手算时先看什么 |
| --- | --- | --- |
| [Prim](#code-prim) 和 [Kruskal](#code-kruskal) | `prim_kruskal.cpp` | `dist` 是一条边的权，`compNum[i]` 是分量编号 |
| [Dijkstra](#code-dijkstra) 和 [Floyd](#code-floyd) | `AMNet_Floyd_DSA_261126_1420.cpp` | `preNode` 存下标，`prev` 存顶点名。该文件也有另一版最小生成树 |
| [拓扑排序](#code-topo) | `AMGraph_Topo_DSA_261126_1420.cpp` | 按下标反复扫描，队列只保存已排好的结果 |

**练习版**配下面的公共框架使用。每个算法选一种实现即可，同名函数不要重复粘贴。关键路径和强化题都用练习版框架。

**存储约定**　顶点下标从 0 开始。课件的网用 ∞ 表示无边，这几份代码用 `adjMatrix[i][j] == 0` 表示无边，带权例题使用正整数边权，路径长度在 `int` 范围内。若允许零权边，要另设无边标记并同步修改判边条件。

<details markdown="1">
<summary>练习版公共框架 · 用 C++11 单独运行某个算法</summary>

把要运行的练习版代码放到下面标注的位置，再在 `main` 中调用。顶点名互不相同。这里用标准队列提供与课堂 `LinkQueue` 相同的三个操作。

```cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <sstream>
#include <string>
#include <vector>
using namespace std;

template <class T>
struct LinkQueue {
    queue<T> q;

    bool isEmpty() { return q.empty(); }
    void enQueue(T x) { q.push(x); }
    T deQueue() {
        T x = q.front();
        q.pop();
        return x;
    }
};

template <class T>
class AMGraph {
    struct VertexList {
        vector<T> data;

        T getEleAtPos(int i) { return data[i]; }
        int locateEle(T value) {
            for (int i = 0; i < (int)data.size(); i++) {
                if (data[i] == value) return i;
            }
            return -1;
        }
    };

    VertexList verList;
    int numVer;
    bool directed;
    vector<vector<int>> adjMatrix;

public:
    AMGraph(const T a[], int n, bool isDirected) {
        numVer = n;
        directed = isDirected;
        verList.data.assign(a, a + n);
        adjMatrix.assign(n, vector<int>(n, 0));
    }

    void addEdge(T u, T v, int w = 1) {
        int i = verList.locateEle(u);
        int j = verList.locateEle(v);
        if (i == -1 || j == -1) return;
        adjMatrix[i][j] = w;
        if (!directed) adjMatrix[j][i] = w;
    }

    // 在 Prim 或 Kruskal 返回的无向树上调用
    void printTree() {
        long long cost = 0;
        for (int i = 0; i < numVer; i++) {
            for (int j = i + 1; j < numVer; j++) {
                int w = adjMatrix[i][j];
                if (w == 0) continue;
                cout << verList.getEleAtPos(i) << " - "
                     << verList.getEleAtPos(j) << "  " << w << endl;
                cost += w;
            }
        }
        cout << "cost = " << cost << endl;
    }

    // 在这里粘贴下文的成员函数及其辅助函数
};

int main() {
    char names[] = {'A', 'F', 'C'};
    AMGraph<char> g(names, 3, false);
    g.addEdge('A', 'F', 19);
    g.addEdge('A', 'C', 46);
    g.addEdge('F', 'C', 25);
    // 粘贴 Dijkstra 那一整段后，取消下一行的注释
    // g.printDijkstra(0);

    // 练习生成树时，粘贴相应算法，再取消以下三行的注释
    // AMGraph<char>* tree = g.PrimMST();  // 或 g.KruskalMST()
    // if (tree != nullptr) tree->printTree();
    // delete tree;
    return 0;
}
```

调用 `g.printDijkstra(0)` 时，从 A 到 C 输出 A → F → C，距离为 44。Prim 和 Kruskal 返回一棵新树的指针，调用者用完后应 `delete`。关键路径会用到拓扑排序中的 `getTopoOrder`，固定终点最短路径会用到 `Dijkstra`。

</details>

## 一、最小生成树

### 1、定义与 MST 性质（第 86–87 页）

设 G = (V, E) 是一个**无向连通网**。

- **生成树**是包含 G 中**全部顶点**的一个**极小连通子图**，恰有 n−1 条边。
- **生成树的代价**是这棵生成树上**各边的权值之和**。
- **最小生成树（MST）**是在 G 的**所有生成树中代价最小**的生成树。最小代价是确定的，达到这个代价的树可能有多棵。例如用最低总造价把 n 个城市连成通信网络。

**MST 性质**　设 U 是顶点集 V 的一个**非空真子集**。若边 (u, v) 满足 u ∈ U、v ∈ V − U，且它在**所有一端在 U、另一端在 V − U 的边**中权值最小，则**必存在一棵包含 (u, v) 的最小生成树**。

> 选边时先限定范围，再比较边权。若有多条并列最轻的跨界边，每一条都能出现在某棵最小生成树中。若它是唯一最轻的跨界边，则每棵最小生成树都包含它。

**为什么成立？** 取一棵最小生成树 T。如果 (u, v) 已在 T 中，结论成立。否则把它加入 T 就形成一个环。沿 T 中原来从 u 到 v 的路径走，必然还有一条边跨过 U 和 V − U。删去这条边，仍然连通且无环。加入边的权值不大于删去边的权值，新树的代价就不会变大，因而也是最小生成树。

### 2、普里姆（Prim）算法

#### 思路

1. 先选定 G 中任意一个顶点 A，此时 U = {A}，已选边集 TE 为空。
2. 在所有连接 **U 和 V − U** 的边中选一条权值最小的边 (u, v)。把边加入 TE，把原来在 U 外的顶点 v 加入 U。
3. 继续扩张，直到 U = V。共加入 n−1 条边，此时 T = (V, TE) 就是一棵最小生成树。

**每次都要看整个 U 连出去的边。** 如果只看刚加入的顶点，就可能错过前几轮已有的更小候选边。

#### 用三个数组记住候选边

采用邻接矩阵。对 V − U 中的每个顶点 i，只保留从 U 连到它的最轻边。

| 课堂代码 | 课件写法 | 含义 |
| --- | --- | --- |
| `isInU[i]` | i 是否属于 U | 顶点 i 是否已选 |
| `dist[i]` | `shortEdge[i].lowcost` | 从 U 接到 i 的最小**单条边权**。无候选边时，课件写 ∞，老师写 −1 |
| `from[i]` | `shortEdge[i].adjvex` | 这条候选边在 U 里的端点下标，无候选边时为 −1 |

初始化时只把第 0 个顶点放入 U。若 0 到 i 有边，`dist[i]` 取直接边权，`from[i] = 0`。每轮从集合外挑一个 `dist` 有效且最小的顶点 k，把边 `(from[k], k)` 加入生成树，把 k 加入 U。

**更新时只看新边。** 对仍在 U 外的 i，先检查 k 到 i 是否有边。若有，且它比原候选边更轻或原来没有候选边，就同时改写 `dist[i]` 和 `from[i]`。练习版把这个 `dist` 改名为 `minEdge`，便于和 [Dijkstra 的累计距离](#compare-dist) 区分。

#### 例　从 A 开始（第 89–97 页）

原图有 9 条边，按权值排列为 BE(12)、CD(17)、AF(19)、CF(25)、DF(25)、EF(26)、AB(34)、DE(38)、AC(46)。表中 `F/25` 表示 `from` 指向 F、`dist = 25`，横线表示该点已选。

| 本轮加入后 U 中的顶点 | B | C | D | E | F | 下一条边 |
| --- | --- | --- | --- | --- | --- | --- |
| A | A/34 | A/46 | ∞ | ∞ | A/19 | AF |
| A、F | A/34 | F/25 | F/25 | F/26 | — | FC |
| A、F、C | A/34 | — | C/17 | F/26 | — | CD |
| A、F、C、D | A/34 | — | — | F/26 | — | FE |
| A、F、C、D、E | E/12 | — | — | — | — | EB |

F 加入后，C 的候选值由 46 降到 25。D 加入后，DE 的权为 38，大于 FE 的 26，所以 E 的候选边仍是 FE。最终总代价为 **19 + 25 + 17 + 26 + 12 = 99**。

<a name="code-prim"></a>

**同一条 FC，为什么写 25？** 已经选了 AF(19)，此时 U = {A,F}。把 C 接到树上，可以选 AC(46) 或 FC(25)，新增的代价是 **25**。若问从 A 经 F 到 C 走多远，才算 **19 + 25 = 44**。

<details markdown="1">
<summary>课堂 C++ · PrimMST() 用 dist 和 from 选边</summary>

`prim_kruskal.cpp` 从下标 1 开始扫描，因为第 0 个顶点已经在 U 中。`minInd` 是新加入的顶点，`from[minInd]` 是它在树中的邻点。返回的树用完后由调用者 `delete`。

```cpp
AMGraph<T>* PrimMST() {
    if (directed || numVer == 0) return nullptr;
    vector<T> arr(numVer);
    for (int i = 0; i < numVer; i++)
        arr[i] = verList.getEleAtPos(i);
    AMGraph<T>* amg = new AMGraph<T>(arr.data(), numVer, false);

    vector<bool> isInU(numVer, false);
    vector<int> dist(numVer, -1), from(numVer, -1);
    isInU[0] = true;
    int numU = 1;
    for (int i = 1; i < numVer; i++) {
        if (adjMatrix[0][i] == 0) continue;
        dist[i] = adjMatrix[0][i];
        from[i] = 0;
    }

    while (numU < numVer) {
        int minDist = -1, minInd = -1;
        for (int i = 1; i < numVer; i++) {
            if (isInU[i] || dist[i] == -1) continue;
            if (minDist == -1 || dist[i] < minDist) {
                minDist = dist[i];
                minInd = i;
            }
        }
        if (minInd == -1) {  // 没有边能再接出一个点
            delete amg;
            return nullptr;
        }
        isInU[minInd] = true;
        numU++;
        amg->addEdge(verList.getEleAtPos(minInd),
                     verList.getEleAtPos(from[minInd]), minDist);

        for (int i = 1; i < numVer; i++) {
            if (isInU[i] || adjMatrix[minInd][i] == 0) continue;
            // 新候选只有一条边，不加 dist[minInd]
            if (dist[i] == -1 || adjMatrix[minInd][i] < dist[i]) {
                dist[i] = adjMatrix[minInd][i];
                from[i] = minInd;
            }
        }
    }
    return amg;
}
```

</details>

<details markdown="1">
<summary>课堂 C++ · 另一版 PrimMST() 用 fromWhichU、tmpV、tmpW</summary>

`AMNet_Floyd_DSA_261126_1420.cpp` 中的 `fromWhichU`、`tmpV`、`tmpW` 分别对应上一版的 `from`、`minInd`、`minDist`。这一版读 `adjMatrix[i][tmpV]`，因为无向图的矩阵对称，交换这两个下标不影响结果。

```cpp
AMGraph<T>* PrimMST() {
    if (directed || numVer == 0) return nullptr;
    vector<T> vers(numVer);
    for (int i = 0; i < numVer; i++)
        vers[i] = verList.getEleAtPos(i);
    AMGraph<T>* amg = new AMGraph<T>(vers.data(), numVer);

    vector<bool> isInU(numVer, false);
    vector<int> dist(numVer, -1), fromWhichU(numVer, -1);
    isInU[0] = true;
    dist[0] = 0;
    int countU = 1;
    for (int i = 1; i < numVer; i++) {
        if (adjMatrix[0][i] == 0) continue;
        dist[i] = adjMatrix[0][i];
        fromWhichU[i] = 0;
    }

    while (countU < numVer) {
        int tmpW = -1, tmpV = -1;
        for (int i = 0; i < numVer; i++) {
            if (isInU[i] || dist[i] == -1) continue;
            if (tmpW == -1 || dist[i] < tmpW) {
                tmpW = dist[i];
                tmpV = i;
            }
        }
        if (tmpV == -1) {  // 没有边能再接出一个点
            delete amg;
            return nullptr;
        }
        isInU[tmpV] = true;
        countU++;
        amg->addEdge(verList.getEleAtPos(tmpV),
                     verList.getEleAtPos(fromWhichU[tmpV]), tmpW);

        for (int i = 0; i < numVer; i++) {
            if (isInU[i] || adjMatrix[i][tmpV] == 0) continue;
            // 新候选只有一条边，不加 dist[tmpV]
            if (dist[i] == -1 || adjMatrix[i][tmpV] < dist[i]) {
                dist[i] = adjMatrix[i][tmpV];
                fromWhichU[i] = tmpV;
            }
        }
    }
    return amg;
}
```

</details>

<details markdown="1">
<summary>练习版 C++ · Prim 用 minEdge 记单条边权</summary>

`minEdge[i]` 是原笔记中 Prim 的 `dist[i]`，用 −1 表示还没有边可以接到 i。选中 k 后，只比较**新边的权值** `adjMatrix[k][i]`。函数返回新树的指针，输入为有向图、空图或非连通图时返回 `nullptr`。

```cpp
AMGraph<T>* PrimMST() {
    if (directed || numVer == 0) return nullptr;

    // 构造函数把顶点数据复制到新图的顶点表里
    vector<T> arr(numVer);
    for (int i = 0; i < numVer; i++) {
        arr[i] = verList.getEleAtPos(i);
    }
    AMGraph<T>* amg = new AMGraph<T>(arr.data(), numVer, false);

    vector<bool> isInU(numVer, false);
    vector<int> minEdge(numVer, -1);
    vector<int> from(numVer, -1);

    isInU[0] = true;
    for (int i = 1; i < numVer; i++) {
        if (adjMatrix[0][i] != 0) {
            minEdge[i] = adjMatrix[0][i];
            from[i] = 0;
        }
    }

    int numU = 1;
    while (numU < numVer) {
        int k = -1;
        for (int i = 0; i < numVer; i++) {
            if (isInU[i] || minEdge[i] == -1) continue;
            if (k == -1 || minEdge[i] < minEdge[k]) {
                k = i;
            }
        }
        if (k == -1) {  // 还有顶点，但已经没有边能接进来
            delete amg;
            return nullptr;
        }

        isInU[k] = true;
        numU++;
        amg->addEdge(verList.getEleAtPos(from[k]),
                     verList.getEleAtPos(k), minEdge[k]);

        for (int i = 0; i < numVer; i++) {
            int w = adjMatrix[k][i];
            if (isInU[i] || w == 0) continue;
            // 接入 i 只付这一条边的代价
            if (minEdge[i] == -1 || w < minEdge[i]) {
                minEdge[i] = w;
                from[i] = k;
            }
        }
    }
    return amg;  // 调用者用完后负责释放
}
```

</details>

**复杂度**　矩阵版每轮扫描一次候选值，再扫描新顶点的一行或一列，共 n−1 轮，时间 **O(n²)**。除返回的树外，辅助空间 **O(n)**。新树也用邻接矩阵存储，占 O(n²) 空间。适合稠密图。

### 3、克鲁斯卡尔（Kruskal）算法

#### 思路　不断填入边，看连通分量

1. 令 U = V，已选边集 TE 为空。此时 T 中有 n 个连通分量，即 n 个独立的顶点。
2. 将 G 的边按**权值从小到大**排序，每次考察一条还没考察过的边 (u, v)。
3. 若 u、v 位于 **T 的两个不同连通分量**，加入该边并合并这两个分量。若已在同一分量，加入会形成回路，舍去该边。
4. 选满 n−1 条边时只剩一个连通分量，算法结束。若所有边都考察完仍选不够，原图不连通，得到的是最小生成森林。

#### 例　与 Prim 使用同一张图（第 101–116 页）

<img width="515" height="250" alt="屏幕截图 2026-11-20 180207" src="https://github.com/user-attachments/assets/122a40dd-6e73-455d-afc7-1eaf4cf81471" />

| 考察的边 | 操作 | 操作后各连通分量的顶点集 |
| --- | --- | --- |
| BE(12) | 并 B、E | {B,E}、{A}、{C}、{D}、{F} |
| CD(17) | 并 C、D | {B,E}、{C,D}、{A}、{F} |
| AF(19) | 并 A、F | {B,E}、{C,D}、{A,F} |
| CF(25) | 并 {A,F} 和 {C,D} | {A,F,C,D}、{B,E} |
| DF(25) | D、F 已经连通，舍去 | {A,F,C,D}、{B,E} |
| EF(26) | 合并最后两个分量 | {A,B,C,D,E,F} |

总代价仍为 **12 + 17 + 19 + 25 + 26 = 99**。若先考察同权的 DF，再考察 CF，就会选 DF、舍 CF，得到另一棵代价同为 99 的最小生成树。

<a name="code-kruskal"></a>

#### 课堂写法　给每个顶点直接标上分量编号

**判断是否成环**只要比较两个端点的分量编号。编号相同就跳过，编号不同就收下这条边，分量数减 1。合并时要改掉**整个分量**的编号，只改边的两个端点会漏掉已与它们连通的其他点。

| 看哪一项 | `prim_kruskal.cpp` | `AMNet_Floyd_DSA_261126_1420.cpp` |
| --- | --- | --- |
| 存边 | `edges[i]` 存两个顶点名和权值 | `edgeSt[i]`、`edgeEn[i]` 存下标，`weight[i]` 存权值 |
| 顶点 i 的分量编号 | `compNum[i]` | `componentNum[i]` |
| 还剩几个分量 | `compCount` | `compNum` |
| 合并规则 | 两个分量统一用较小的编号 | 终点所在分量改用起点所在分量的编号 |

按 A、B、C、D、E、F 的顺序，把上面例题的两个编号数组并排写出来。上三角按行取边，相同权值不交换，所以先看 CF，再看 DF。

| 刚处理的边 | 第一份的 `compNum[]` | 第二份的 `componentNum[]` | 分量数 |
| --- | --- | --- | --- |
| 初始 | `0 1 2 3 4 5` | `0 1 2 3 4 5` | 6 |
| BE | `0 1 2 3 1 5` | `0 1 2 3 1 5` | 5 |
| CD | `0 1 2 2 1 5` | `0 1 2 2 1 5` | 4 |
| AF | `0 1 2 2 1 0` | `0 1 2 2 1 0` | 3 |
| CF | `0 1 0 0 1 0` | `2 1 2 2 1 2` | 2 |
| DF，舍去 | `0 1 0 0 1 0` | `2 1 2 2 1 2` | 2 |
| EF | `0 0 0 0 0 0` | `1 1 1 1 1 1` | 1 |

合并 CF 时，第一份取 0，第二份沿用 C 的编号 2。两种写法中 D、F 都已有相同的编号，所以都会舍去 DF。

<details markdown="1">
<summary>课堂 C++ · KruskalMST() 用 Edge 数组、compNum 和 compCount</summary>

`prim_kruskal.cpp` 的 `Edge<T>` 有 `start`、`end`、`weight` 三个成员。查分量之前先把顶点名转为下标。老师的例题默认图连通，以下两版都加了边数上界，边用完还不连通时返回 `nullptr`。

```cpp
AMGraph<T>* KruskalMST() {
    if (directed || numVer == 0) return nullptr;
    vector<T> arr(numVer);
    for (int i = 0; i < numVer; i++)
        arr[i] = verList.getEleAtPos(i);
    AMGraph<T>* amg = new AMGraph<T>(arr.data(), numVer, false);

    // 对称矩阵只读上三角，无向边只收一次
    vector<Edge<T>> edges(numEdge);
    int index = 0;
    for (int i = 0; i < numVer; i++) {
        for (int j = i + 1; j < numVer; j++) {
            if (adjMatrix[i][j] == 0) continue;
            edges[index].start = verList.getEleAtPos(i);
            edges[index].end = verList.getEleAtPos(j);
            edges[index].weight = adjMatrix[i][j];
            index++;
        }
    }

    for (int i = 0; i < numEdge; i++) {
        for (int j = 0; j + 1 < numEdge; j++) {
            if (edges[j].weight > edges[j + 1].weight) {
                Edge<T> ed = edges[j];
                edges[j] = edges[j + 1];
                edges[j + 1] = ed;
            }
        }
    }

    int compCount = numVer;
    vector<int> compNum(numVer);
    for (int i = 0; i < numVer; i++) compNum[i] = i;

    index = 0;
    while (compCount > 1 && index < numEdge) {
        Edge<T> ed = edges[index++];
        int sInd = verList.locateEle(ed.start);
        int eInd = verList.locateEle(ed.end);
        if (compNum[sInd] == compNum[eInd]) continue;

        amg->addEdge(ed);
        compCount--;
        // 修改数组前保存两个旧编号，避免改到一半丢失原来的编号
        int oldNum1 = compNum[sInd], oldNum2 = compNum[eInd];
        int newComp = oldNum1 < oldNum2 ? oldNum1 : oldNum2;
        for (int i = 0; i < numVer; i++) {
            if (compNum[i] == oldNum1 || compNum[i] == oldNum2)
                compNum[i] = newComp;
        }
    }
    if (compCount > 1) {
        delete amg;
        return nullptr;
    }
    return amg;
}
```

</details>

<details markdown="1">
<summary>课堂 C++ · 另一版 KruskalMST() 用三个数组、componentNum 和 compNum</summary>

`AMNet_Floyd_DSA_261126_1420.cpp` 直接保存下标，判断分量时可以直接查数组。合并之前先记住终点原来所属分量的编号。

```cpp
AMGraph<T>* KruskalMST() {
    if (directed || numVer == 0) return nullptr;
    vector<T> vers(numVer);
    for (int i = 0; i < numVer; i++)
        vers[i] = verList.getEleAtPos(i);
    AMGraph<T>* amg = new AMGraph<T>(vers.data(), numVer);

    vector<int> edgeSt(numEdge), edgeEn(numEdge), weight(numEdge);
    int index = 0;
    for (int i = 0; i < numVer; i++) {
        for (int j = i + 1; j < numVer; j++) {
            if (adjMatrix[i][j] == 0) continue;
            edgeSt[index] = i;
            edgeEn[index] = j;
            weight[index] = adjMatrix[i][j];
            index++;
        }
    }
    for (int i = 0; i < numEdge; i++) {
        for (int j = 0; j + 1 < numEdge; j++) {
            if (weight[j] <= weight[j + 1]) continue;
            // 同一条边的三个数据必须一起交换
            int tmp = weight[j];
            weight[j] = weight[j + 1];
            weight[j + 1] = tmp;
            tmp = edgeSt[j];
            edgeSt[j] = edgeSt[j + 1];
            edgeSt[j + 1] = tmp;
            tmp = edgeEn[j];
            edgeEn[j] = edgeEn[j + 1];
            edgeEn[j + 1] = tmp;
        }
    }

    vector<int> componentNum(numVer);
    for (int i = 0; i < numVer; i++) componentNum[i] = i;
    int compNum = numVer;
    index = 0;
    while (compNum > 1 && index < numEdge) {
        int u = edgeSt[index], v = edgeEn[index];
        int w = weight[index++];
        if (componentNum[u] == componentNum[v]) continue;

        amg->addEdge(verList.getEleAtPos(u), verList.getEleAtPos(v), w);
        int numToSetTo = componentNum[u];
        int numNeedingChange = componentNum[v];
        for (int i = 0; i < numVer; i++) {
            if (componentNum[i] == numNeedingChange)
                componentNum[i] = numToSetTo;
        }
        compNum--;
    }
    if (compNum > 1) {
        delete amg;
        return nullptr;
    }
    return amg;
}
```

</details>

**课堂版复杂度**　从矩阵取边用 O(n²)，冒泡排序用 O(e²)。每次成功合并扫描 n 个顶点，最多合并 n−1 次。第一份按顶点名查下标还需 O(ne)。因为 2ne ≤ n² + e²，两份总时间都是 **O(n² + e²)**，除返回的树外辅助空间 O(n + e)。

#### 课件写法　边集数组和并查集

边集数组的每一项用三元组 `(from, to, weight)` 保存。另用 `parent` 数组记录各顶点在并查集里的双亲。

- 初始化 `parent[i] = -1`，每个顶点各自为根。
- **查找**时反复令 `v = parent[v]`，直到 `parent[v] == -1`。例如 `parent[2] = 1`、`parent[1] = 0`、`parent[0] = -1`，则 2 的根为 0。
- **合并**时先找两个根，再让一个根指向另一个根。判断两个顶点是否连通要比较**最终的根**。并查集的双亲关系只记录分组，实际选了哪些边要另存。

```text
初始化 parent 数组，令 num = 0
将边集数组按 weight 从小到大排序
依次考察每条边 (u, v, w)
    r1 = 找根(u)
    r2 = 找根(v)
    若 r1 == r2，跳过这条边
    将 (u, v, w) 加入 TE
    parent[r2] = r1
    num 加 1
    若 num == n−1，结束
```

第 115 页按 A 至 F 编号 0 至 5。考察 DF 时，D 的查找链是 3 → 2，F 的查找链是 5 → 0 → 2。直接双亲虽然不同，根却都是 2，所以舍去 DF。

<details markdown="1">
<summary>练习版 C++ · Kruskal 用排序和并查集</summary>

沿用课件的 `parent[root] == -1` 约定。`findRoot` 在回溯时让沿途顶点直接指向根，这就是路径压缩。合并时把较小的树挂到较大的树下，`size` 只在根的位置记录分量大小。

```cpp
struct Edge {
    int from;
    int to;
    int weight;
};

// 权相同时按两个端点的下标排序，方便复现课件中的选边顺序
static bool edgeLess(const Edge& a, const Edge& b) {
    if (a.weight != b.weight) return a.weight < b.weight;
    if (a.from != b.from) return a.from < b.from;
    return a.to < b.to;
}

int findRoot(int v, vector<int>& parent) {
    if (parent[v] == -1) return v;
    parent[v] = findRoot(parent[v], parent);
    return parent[v];
}

AMGraph<T>* KruskalMST() {
    if (directed || numVer == 0) return nullptr;

    // 1. 无向图只取上三角，每条边只存一次
    vector<T> arr(numVer);
    vector<Edge> edges;
    for (int i = 0; i < numVer; i++) {
        arr[i] = verList.getEleAtPos(i);
        for (int j = i + 1; j < numVer; j++) {
            if (adjMatrix[i][j] != 0) {
                edges.push_back({i, j, adjMatrix[i][j]});
            }
        }
    }
    sort(edges.begin(), edges.end(), edgeLess);

    // 2. 每个顶点自成一个分量
    vector<int> parent(numVer, -1);
    vector<int> size(numVer, 1);
    AMGraph<T>* tree = new AMGraph<T>(arr.data(), numVer, false);
    int count = 0;

    // 3. 找根判环，异根才收下当前边
    for (const Edge& edge : edges) {
        int r1 = findRoot(edge.from, parent);
        int r2 = findRoot(edge.to, parent);
        if (r1 == r2) continue;

        tree->addEdge(arr[edge.from], arr[edge.to], edge.weight);
        if (size[r1] < size[r2]) swap(r1, r2);
        parent[r2] = r1;
        size[r1] += size[r2];

        count++;
        if (count == numVer - 1) break;
    }

    if (count < numVer - 1) {
        delete tree;
        return nullptr;  // 图不连通，无法生成一棵覆盖全图的树
    }
    return tree;
}
```

`tree->addEdge` 存入的是**原边的两个端点**。`r1` 和 `r2` 只用来合并分量。按大小合并和路径压缩可能改变 `parent` 的形状，同一分量内的点仍会查到同一个根。

从邻接矩阵提取边需要 O(n²)，排序 O(e log e)。这个版本总时间为 **O(n² + e log e)**，除返回的树外，辅助空间为 O(n + e)。

</details>

**并查集版复杂度**　练习版的 `sort` 用 O(e log e)。课件中朴素的 `parent` 查找一次最坏要走 O(n) 层，全部查找最坏 O(en)。若已给出边集数组，且并查集使用按秩合并和路径压缩，连通图上总时间通常记为 **O(e log e)**，主要花在排序上。Kruskal 适合稀疏图。

## 二、最短路径算法

**最短路径**是在指定两顶点之间，所有路径中**路径长度最小**的路径。非网图比较经过的**边数**，网图比较经过的**各边权值之和**。两点不可达时，距离记为 ∞。

课件第 117–118 页中，从 A 到 E，按边数算直接走 AE 最短。按权值算，AE 为 100，ADE 为 90，ABCE 为 70，**ADCE 为 60**。

### 1、单源点最短路径问题与 Dijkstra 算法

**单源点最短路径问题**　给定带权有向图 G = (V, E) 和一个**固定的源点** v ∈ V，求**从 v 到其余各顶点**的最短路径。Dijkstra 算法要求**边权非负**，按最短距离从小到大（允许相等）的次序确定各顶点的最短路径。

#### 算法思路与实现

用带权邻接矩阵存储图。集合 S 存放**已经确定最短距离**的顶点。

| 数组 | 含义 | 按课件初始化 |
| --- | --- | --- |
| `s[i]` | 顶点 i 是否已经加入 S | 只有源点为 true |
| `dist[i]` | 从源点到 i，**中间顶点只允许取自 S** 时的最短距离 | 源点为 0，其余取源点到 i 的直接边权，无弧为 ∞ |
| `path[i]` | 对应距离的路径。课件存从源点到 i 的字符串，也可只存 i 的前驱 | 有直接弧则记源点和 i，无弧则记空串。前驱写法对应源点下标和 −1 |

每次在 **V − S** 中选 `dist` 最小的顶点 k，确定它的最短距离并把它加入 S。然后逐个检查 k 的出边，看从源点**先到 k，再沿 k → j 走**是否能比原来的方案更短。若更短，就同时更新距离和路径，这一步称为**松弛**。

**为什么选中 k 就能确定？** 从源点出发的任一条通往 k 的路径，都要第一次离开 S。走到第一个集合外顶点 x 时，已经走过的长度至少是 `dist[x]`，又有 `dist[x] ≥ dist[k]`。剩下的边权非负，故整条路径不可能短于当前的 `dist[k]`。

#### 伪代码（用前驱存路径）

下面从空集 S 开始，第一次选中源点 a 并更新它的邻接点后，就得到课件的初始状态。

```text
对每个顶点 i
    dist[i] = ∞，path[i] = -1，s[i] = false
dist[a] = 0

重复至多 n 次
    在 s[i] 为 false 的顶点中选 dist[i] 最小的一个，记作 k
    若没有可选顶点或 dist[k] 为 ∞，结束循环
    s[k] = true
    对每个尚未确定且存在弧 k → j 的顶点 j
        新距离 = dist[k] + w(k, j)
        若 新距离 < dist[j]
            dist[j] = 新距离
            path[j] = k
```

循环结束后，`dist[j] = ∞` 表示源点到不了 j。若可达，从 j 沿 `path` 倒推到源点，再逆序输出，即为**从源点到 j** 的路径。

#### 例　从 A 出发（第 121–125 页）

弧为 AB(10)、AD(30)、AE(100)、BC(50)、DC(20)、DE(60)、CE(10)。表中每一行是该轮确定一个顶点并完成松弛后的结果。

| S | 到 B | 到 C | 到 D | 到 E | 本轮更新 |
| --- | --- | --- | --- | --- | --- |
| {A} | 10 | ∞ | 30 | 100 | 先看 A 的直接出边 |
| {A,B} | 10 | 60 | 30 | 100 | 经 B 到 C，10 + 50 = 60 |
| {A,B,D} | 10 | 50 | 30 | 90 | 经 D 到 C、E，分别为 30 + 20、30 + 60 |
| {A,B,D,C} | 10 | 50 | 30 | 60 | 经 C 到 E，50 + 10 = 60 |
| {A,B,D,C,E} | 10 | 50 | 30 | 60 | 全部确定 |

E 的前驱最终为 C，C 的前驱为 D，D 的前驱为 A。倒推得到 E ← C ← D ← A，正向输出 **A → D → C → E**，长度为 **60**。

<a name="code-dijkstra"></a>

**课堂版怎样记录路径？**　`g.printDijkstra('A')` 传入顶点名，`sIndex` 才是源点的下标。`isInS` 标记已确定的点，`countS` 记录个数。`dist[i] == -1` 表示暂时不可达，`preNode[i]` 只存 i 的**直接前驱下标**，每次缩短距离时一起改。

按 A 至 E 编号 0 至 4。上题最后 `preNode = [-1, 0, 3, 0, 2]`。从 E 往回查，依次把 4、2、3、0 压入栈，弹出时就得到 A → D → C → E。源点的前驱也是 −1，判断不可达要看 `dist`。

<details markdown="1">
<summary>课堂 C++ · printDijkstra(T st) 传顶点名，用 preNode 和栈还原路径</summary>

对应 `AMNet_Floyd_DSA_261126_1420.cpp`。原程序在最后多压入一个 −1 再弹掉。下面在压栈前判断，遇到 −1 就停。

```cpp
void printDijkstra(T st) {
    int sIndex = verList.locateEle(st);
    if (sIndex == -1) return;
    vector<int> dist(numVer, -1), preNode(numVer, -1);
    vector<bool> isInS(numVer, false);

    dist[sIndex] = 0;
    isInS[sIndex] = true;
    int countS = 1;
    for (int i = 0; i < numVer; i++) {
        if (isInS[i] || adjMatrix[sIndex][i] == 0) continue;
        dist[i] = adjMatrix[sIndex][i];
        preNode[i] = sIndex;
    }

    while (countS < numVer) {
        int smallestDist = -1, corrIndex = -1;
        for (int i = 0; i < numVer; i++) {
            if (isInS[i] || dist[i] == -1) continue;
            if (corrIndex == -1 || dist[i] < smallestDist) {
                smallestDist = dist[i];
                corrIndex = i;
            }
        }
        if (corrIndex == -1) break;  // 余下顶点均不可达
        isInS[corrIndex] = true;
        countS++;

        for (int i = 0; i < numVer; i++) {
            if (isInS[i] || adjMatrix[corrIndex][i] == 0) continue;
            // 先从源点走到 corrIndex，再沿这条边走到 i
            int newDist = dist[corrIndex] + adjMatrix[corrIndex][i];
            if (dist[i] == -1 || newDist < dist[i]) {
                dist[i] = newDist;
                preNode[i] = corrIndex;
            }
        }
    }

    for (int i = 0; i < numVer; i++) {
        cout << verList.getEleAtPos(i) << "  ";
        if (dist[i] == -1) {
            cout << "Unreachable" << endl;
            continue;
        }
        LinkStack<int> s;
        int j = i;
        while (j != -1) {
            s.push(j);
            j = preNode[j];
        }
        while (!s.isEmpty()) {
            cout << verList.getEleAtPos(s.pop());
            if (!s.isEmpty()) cout << " -> ";
        }
        cout << ", cost = " << dist[i] << endl;
    }
}
```

</details>

<details markdown="1">
<summary>练习版 C++ · Dijkstra 传源点下标，另存距离和前驱</summary>

`start` 是源点下标。`Dijkstra` 把结果写入两个数组，`dist[j]` 存最短距离，`path[j]` 存最短路上 j 的前一个顶点。`printDijkstra` 负责从终点倒推，再正向输出。默认沿出边走，最后一个参数留给篇末的固定终点题。

```cpp
void Dijkstra(int start, vector<long long>& dist, vector<int>& path,
              bool reverseEdges = false) {
    vector<bool> s(numVer, false);
    dist.assign(numVer, -1);  // -1 表示当前不可达
    path.assign(numVer, -1);
    if (start < 0 || start >= numVer) return;
    dist[start] = 0;

    for (int round = 0; round < numVer; round++) {
        // 1. 找到集合外、离源点最近的可达顶点 k
        int k = -1;
        for (int i = 0; i < numVer; i++) {
            if (s[i] || dist[i] == -1) continue;
            if (k == -1 || dist[i] < dist[k]) k = i;
        }
        if (k == -1) break;
        s[k] = true;

        // 2. 看“从源点走到 k，再走一条边到 j”能否缩短距离
        for (int j = 0; j < numVer; j++) {
            int w = adjMatrix[k][j];
            if (reverseEdges) w = adjMatrix[j][k];
            if (s[j] || w == 0) continue;

            long long newDist = dist[k] + w;
            if (dist[j] == -1 || newDist < dist[j]) {
                dist[j] = newDist;
                path[j] = k;
            }
        }
    }
}

void printDijkstra(int start) {
    vector<long long> dist;
    vector<int> path;
    Dijkstra(start, dist, path);

    for (int i = 0; i < numVer; i++) {
        if (dist[i] == -1) {
            cout << verList.getEleAtPos(i) << " unreachable" << endl;
            continue;
        }
        // i -> 前驱 -> ... -> 源点
        vector<int> route;
        for (int v = i; v != -1; v = path[v]) {
            route.push_back(v);
        }
        for (int j = (int)route.size() - 1; j >= 0; j--) {
            cout << verList.getEleAtPos(route[j]);
            if (j > 0) cout << " -> ";
        }
        cout << " , cost = " << dist[i] << endl;
    }
}
```

以课件中的 A 为下标 0，调用 `g.printDijkstra(0)`，到 E 的一行应为 `A -> D -> C -> E , cost = 60`。只想用距离和前驱数组时，直接调用 `g.Dijkstra(0, dist, path)`。

</details>

**复杂度**　矩阵版每轮选最小值和松弛各用 O(n)，求一个源点到其余所有顶点共 **O(n²)**。用前驱记录路径时，辅助空间 O(n)。轮流以每个顶点为源点调用 n 次，总时间为 **O(n³)**。

<a name="compare-dist"></a>

#### 老师两份代码都叫 dist，写哪一行才能区分？

| 同样在选最小值 | Prim | Dijkstra |
| --- | --- | --- |
| 数组中存什么 | `dist[j]`，从已选集合接到 j 的最小**单条边权** | `dist[j]`，从源点到 j 的当前最短**路径长度** |
| 新加入 k 后，拿什么与旧值比较 | `adjMatrix[k][j]` | `dist[k] + adjMatrix[k][j]` |
| 同步记录谁 | `from[j] = k`，选中这条边时接在 k 上 | `preNode[j] = k`，最短路上到 j 的前一步是 k |
| 例　AF = 19，FC = 25，AC = 46 | 选中 F 后，`dist[C] = 25` | 选中 F 后，`dist[C] = 19 + 25 = 44` |
| 例　旧值 9，新边权 4 | 更新为 4 | 若到 k 已花 7，则 7 + 4 = 11，保留 9 |

### 2、每一对顶点之间的最短路径与 Floyd 算法

**每一对顶点之间的最短路径问题**　给定带权有向图 G = (V, E)，对**任意一对不同顶点** i、j，求从 i 到 j 的最短路径。有向图中 i 到 j 和 j 到 i 要分别求。

#### 思路　不断加入中继点

把可以作为中间顶点的集合记为 U。**每一轮只放宽对中间顶点的限制，起点和终点始终可以取任意顶点。**

1. 初始 U 为空。`dist[i][i] = 0`，不同顶点间有直接弧就填弧权，否则填 ∞。`path[i][j]` 记对应路径，有直接弧时填两端点，无路时填空串。
2. 依次允许顶点 0、1、…、n−1 作中继点。新允许 k 时，比较原来的 i → j 和经过 k 的 i → k → j。若后者更短，同时更新 `dist` 和 `path`，拼接时只写一次 k。
3. 当全部顶点都允许作为中继点时，得到所有点对的最短距离和相应路径。

记 D(k, i, j) 为只允许编号 **0 到 k** 的顶点作为中继点时，i 到 j 的最短距离。用 D(−1, i, j) 表示初始矩阵的对应元素。第 k 轮的递推式为

**D(k, i, j) = min{D(k−1, i, j), D(k−1, i, k) + D(k−1, k, j)}**。

前一项表示不经过 k，后一项把经过 k 的路径拆成两段，两段内部都只需用前一轮允许的顶点。因此三重循环把**中继点 k 放在最外层**，内层枚举所有起点 i 和终点 j。

<img width="496" height="305" alt="屏幕截图 2026-11-24 165011" src="https://github.com/user-attachments/assets/3e32b1c7-ff8e-4fca-b0a8-fbda53326ea5" />

#### 例　dist 和 path 一起更新（第 130–134 页）

每一行按 a、b、c 的顺序列出到三个终点的距离。

| 允许的中继点 | 从 a 出发 | 从 b 出发 | 从 c 出发 | 本轮改变的路径 |
| --- | --- | --- | --- | --- |
| 空集 | 0，4，11 | 6，0，2 | 3，∞，0 | 初始只有直接弧 |
| {a} | 0，4，11 | 6，0，2 | 3，7，0 | c → a → b，3 + 4 = 7 |
| {a,b} | 0，4，6 | 6，0，2 | 3，7，0 | a → b → c，4 + 2 = 6 |
| {a,b,c} | 0，4，6 | 5，0，2 | 3，7，0 | b → c → a，2 + 3 = 5 |

例如第二轮，原来的 `path[a][c]` 为 `ac`。由于 4 + 2 < 11，把 `ab` 和 `bc` 拼成 `abc`，同时把 `dist[a][c]` 改成 6。

<a name="code-floyd"></a>

**课堂版怎样记录路径？**　老师把 Floyd 写成两个函数，各自做一遍三重循环。`distances()` 返回最短距离矩阵，`preNodeDist(bad)` 返回前驱矩阵。`prev[i][j]` 存的是从 i 到 j 的最短路上，**紧挨着 j 的前一个顶点名**。顶点是字母时可用 `g.preNodeDist(' ')`，前提是空格没有用作顶点名。

| 情况 | `dists[i][j]` | `prev[i][j]` |
| --- | --- | --- |
| i = j | 0 | `bad` |
| 初始化时有直接弧 i → j | 弧权 | i 的顶点名 |
| 初始化时 i ≠ j 且无直接弧 | −1 | `bad` |
| 经 k 到 j 首次可达或更短 | `dists[i][k] + dists[k][j]` | `prev[k][j]` |

**为什么不能直接填 k？** 再看 A → D → C → E。按字母顺序，允许 D 作中继点之前，D → C → E 已经比 DE 短。经过 D 更新 A 到 E 时，最后一条边是 CE，所以应填 `prev[D][E]` 中的 **C**。还原路径时固定 A 这一行，从 E 倒查 C、D、A。这里用字母表示行列，代码里要把查出的顶点名转换为下标。

<details markdown="1">
<summary>课堂 C++ · Floyd 求距离矩阵 distances()</summary>

对应 `AMNet_Floyd_DSA_261126_1420.cpp`。两段距离都有效才能相加，不能拿 −1 参与加法。

```cpp
int** distances() {
    int** dists = new int*[numVer];
    for (int i = 0; i < numVer; i++) {
        dists[i] = new int[numVer];
        for (int j = 0; j < numVer; j++)
            dists[i][j] = adjMatrix[i][j] != 0 ? adjMatrix[i][j] : -1;
        dists[i][i] = 0;
    }
    for (int k = 0; k < numVer; k++) {
        for (int i = 0; i < numVer; i++) {
            for (int j = 0; j < numVer; j++) {
                if (i == j || dists[i][k] == -1 || dists[k][j] == -1)
                    continue;
                int newDist = dists[i][k] + dists[k][j];
                if (dists[i][j] == -1 || newDist < dists[i][j]) {
                    dists[i][j] = newDist;
                }
            }
        }
    }
    return dists;
}
```

</details>

<details markdown="1">
<summary>课堂 C++ · Floyd 求前驱矩阵 preNodeDist(T bad)</summary>

只要距离变短或首次可达，就同步更新前驱。`bad` 必须和所有合法顶点名不同。

```cpp
T** preNodeDist(T bad) {
    int** dists = new int*[numVer];
    T** prev = new T*[numVer];
    for (int i = 0; i < numVer; i++) {
        dists[i] = new int[numVer];
        prev[i] = new T[numVer];
        for (int j = 0; j < numVer; j++) {
            dists[i][j] = adjMatrix[i][j] != 0 ? adjMatrix[i][j] : -1;
            prev[i][j] = adjMatrix[i][j] != 0 ? verList.getEleAtPos(i) : bad;
        }
        dists[i][i] = 0;
        prev[i][i] = bad;
    }
    for (int k = 0; k < numVer; k++) {
        for (int i = 0; i < numVer; i++) {
            for (int j = 0; j < numVer; j++) {
                if (i == j || dists[i][k] == -1 || dists[k][j] == -1)
                    continue;
                int newDist = dists[i][k] + dists[k][j];
                if (dists[i][j] == -1 || newDist < dists[i][j]) {
                    dists[i][j] = newDist;
                    prev[i][j] = prev[k][j];  // 最后一条边来自 k 到 j 这一段
                }
            }
        }
    }
    // 此函数只返回前驱表，距离表用完即可释放
    for (int i = 0; i < numVer; i++) delete[] dists[i];
    delete[] dists;
    return prev;
}
```

两个函数返回的矩阵由调用者管理。以 `int** d = g.distances();` 为例，用完先对每一行执行 `delete[] d[i];`，再执行 `delete[] d;`。前驱矩阵同理。

</details>

<details markdown="1">
<summary>练习版 C++ · Floyd 按课件拼路径字符串，printFloyd(v1, v2)</summary>

v1、v2 是顶点下标。这里沿用原来用字符串保存整条路径的写法，用 `<sstream>` 把顶点数据转为字符串。示例矩阵用 0 表示无边，边权为正数，距离数组中的 −1 表示不可达。

```cpp
void printFloyd(int v1, int v2) {
    vector<vector<long long>> dist(numVer, vector<long long>(numVer, -1));
    vector<vector<string>> path(numVer, vector<string>(numVer));
    vector<string> name(numVer);
    for (int i = 0; i < numVer; i++) {
        ostringstream out;
        out << verList.getEleAtPos(i);
        name[i] = out.str();
    }

    for (int i = 0; i < numVer; i++) {
        for (int j = 0; j < numVer; j++) {
            if (i == j) {
                dist[i][j] = 0;
                path[i][j] = name[i];
            } else if (adjMatrix[i][j] != 0) {
                dist[i][j] = adjMatrix[i][j];
                path[i][j] = name[i] + " -> " + name[j];
            }
        }
    }

    for (int k = 0; k < numVer; k++) {
        for (int i = 0; i < numVer; i++) {
            if (dist[i][k] == -1) continue;
            for (int j = 0; j < numVer; j++) {
                if (dist[k][j] == -1) continue;
                long long newDist = dist[i][k] + dist[k][j];
                if (dist[i][j] == -1 || newDist < dist[i][j]) {
                    dist[i][j] = newDist;
                    // 第二段去掉开头重复的中继点名，保留后面的箭头
                    path[i][j] = path[i][k] + path[k][j].substr(name[k].size());
                }
            }
        }
    }

    if (dist[v1][v2] == -1) {
        cout << "Unreachable" << endl;
    } else {
        cout << path[v1][v2] << " , cost = " << dist[v1][v2] << endl;
    }
}
```

</details>

**复杂度**　Floyd 的三重循环共 O(n³) 次距离比较。用距离矩阵和前驱或下一跳矩阵，时间 **O(n³)**、空间 **O(n²)**。练习版用完整字符串记录路径，拼接和保存字符串还要额外花时间和空间。

**边权条件**　一般的 Floyd 算法允许负权边。要使所有可达点对都有有限的最短距离，图中不能有负权回路。若有负权边，应使用与合法距离区分开的无穷大标记。

## 三、有向无环图及其应用

**有向无环图（DAG）**是**不含有向回路**的有向图。把任一有向图的**每个强连通分量各缩成一个顶点**，只保留不同分量之间的弧，得到的图一定是 DAG。若分量之间还能构成环，环上的分量就互相可达，本来就应属于同一个强连通分量。

### 1、AOV 网和拓扑排序

**AOV 网（顶点表示活动的网）**　在一个表示工程的**有向图**中，若用**顶点表示活动**，用**弧表示活动之间的优先关系**，则称这样的有向图为 AOV 网。

弧 ⟨u, v⟩ 表示 u 是 v 的直接前驱，v 是 u 的直接后继，活动 u 必须在 v 开始之前完成。若 u 到 v 有路径，则 u 是 v 的前驱，v 是 u 的后继。一个可行的 AOV 网**不能有回路**，否则活动将间接地以自己完成为开始条件。

<img width="489" height="228" alt="屏幕截图 2026-11-24 165349" src="https://github.com/user-attachments/assets/31cb6b6f-efc8-4872-9b64-91dc1d10867e" />

#### 拓扑序列和拓扑排序（第 139–143 页）

**拓扑序列**　设 G = (V, E) 是具有 n 个顶点的有向图。V 中**全部 n 个顶点的一个线性排列**称为 G 的拓扑序列，当且仅当对**任意**两个顶点 u、v，若从 u 到 v 有一条经过至少一条弧的有向路径，则在该排列中 **u 一定排在 v 之前**。

**拓扑排序**是对一个有向图**构造拓扑序列的过程**。有向图存在拓扑序列**当且仅当它是有向无环图**。检查一个排列时，先确认每个顶点恰好出现一次，再看每条弧是否都从前指向后。沿路径逐条应用这个条件，就能保证整条路径上的先后关系。

课件的选课例子中，每门课是一个顶点，从先修课向后续课画弧。

| 课程 | 编号 | 必须先修完的课程 |
| --- | --- | --- |
| 高等数学 | C₁ | 无 |
| 计算机导论 | C₂ | 无 |
| 离散数学 | C₃ | C₁ |
| 程序设计 | C₄ | C₁、C₂ |
| 数据结构 | C₅ | C₃、C₄ |
| 计算机原理 | C₆ | C₂、C₄ |
| 数据库原理 | C₇ | C₄、C₅、C₆ |

序列 C₁、C₂、C₃、C₄、C₅、C₆、C₇ 合法。交换相互没有先后约束的 C₅、C₆ 仍然合法，所以拓扑序列**可能不唯一**。

<img width="498" height="305" alt="屏幕截图 2026-11-24 165617" src="https://github.com/user-attachments/assets/fa0bf2ab-11fa-4c10-b0ad-eb3737f32475" />

#### 实现思路

1. 统计各顶点入度，把**当前入度为 0** 的顶点全部放入栈或队列。
2. 取出一个顶点 u，输出它，已输出顶点数加 1。
3. 删去 u 和所有**以 u 为弧尾**的弧。实现时只需把 u 的每个直接后继的入度减 1，并把**刚减到 0** 的顶点加入栈或队列。
4. 重复到栈或队列为空。若输出了 n 个顶点，排序成功。若**还有顶点未输出且再也找不到入度为 0 的顶点**，图中存在有向回路。

为什么最后一种情况必有环？从任意剩余顶点开始，总能往回找一个尚未删除的前驱。顶点数有限，反复找前驱必然遇到重复顶点，从而得到有向回路。

#### 例　用栈做拓扑排序（第 145–152 页）

按 A、B、C、D、E、F 的顺序，初始入度为 **3、0、1、3、0、2**。出边表为 B → {A,D}，C → {A,D}，D → {A,F}，E → {C,D,F}。A、F 没有出边。

| 本轮输出 | 入度更新 | 更新后的栈（左边是栈底） |
| --- | --- | --- |
| 初始化 | B、E 入度为 0，依次压栈 | B，E |
| E | C 降为 0，D 降为 2，F 降为 1 | B，C |
| C | A 降为 2，D 降为 1 | B |
| B | A 降为 1，D 降为 0 | D |
| D | A、F 依次降为 0，先压 A 再压 F | A，F |
| F | 无出边 | A |
| A | 无出边 | 空 |

<a name="code-topo"></a>

#### 课堂写法　反复扫描入度数组

老师的 `printTopo()` 每趟从下标 0 扫到 n−1，遇到入度为 0 的点，**立刻把它记入结果并删除它的出边**。`inDeg[i]` 从 0 减到 −1，表示已经处理过。队列 `q` 保存排好的结果，所有扫描结束后才出队打印。

| 同一张图 | 下一点怎么选 | 拓扑序列 |
| --- | --- | --- |
| 课件用栈 | 后入栈的零入度点先出 | E → C → B → D → F → A |
| 练习版用候选队列 | 先入队的零入度点先出 | B → E → C → D → A → F |
| 老师扫 `inDeg` | 继续向右扫，扫过的位置等下一趟 | **B → E → C → D → F → A** |

**手算老师的循环**　第一趟取 B、E。删 E 的出边后 C 入度变成 0，但这一趟已经扫过 C。第二趟取 C、D，删 D 的出边后 A、F 同时变成 0，F 还在右边，当趟就取，A 留到第三趟。第四趟没有变化，`changed` 为假，退出循环。若此时 `numQ < numVer`，剩余子图有环。

<details markdown="1">
<summary>课堂 C++ · printTopo() 扫描 inDeg，队列保存结果</summary>

对应 `AMGraph_Topo_DSA_261126_1420.cpp`。这份代码的队列接口是 `EnQueue`、`DeQueue`、`IsEmpty`，读顶点用 `verList.Get`，注意大小写。

```cpp
void printTopo() {
    if (!directed) {
        cout << "Directed graphs only!" << endl;
        return;
    }
    vector<int> inDeg(numVer, 0);
    for (int i = 0; i < numVer; i++) {
        for (int j = 0; j < numVer; j++) {
            if (adjMatrix[j][i] != 0) inDeg[i]++;  // 按列统计入度
        }
    }

    LinkQueue<int> q;
    int numQ = 0;
    bool changed = true;
    while (changed) {
        changed = false;
        for (int i = 0; i < numVer; i++) {
            if (inDeg[i] == -1) continue;  // 已排好
            if (inDeg[i] != 0) continue;   // 还有前驱
            q.EnQueue(i);
            numQ++;
            changed = true;
            inDeg[i]--;                    // 0 变成 -1
            for (int j = 0; j < numVer; j++) {
                if (inDeg[j] == -1) continue;
                if (adjMatrix[i][j] != 0) inDeg[j]--;  // 按行删出边
            }
        }
    }
    if (numVer != numQ) {
        cout << "Loop detected!" << endl;
        return;
    }
    cout << "Topo order: ";
    while (!q.IsEmpty()) {
        int tmp = q.DeQueue();
        cout << verList.Get(tmp) << " ";
    }
    cout << endl;
}
```

</details>

<details markdown="1">
<summary>练习版 C++ · 队列维护零入度顶点，getTopoOrder 和 printToPo</summary>

课件用邻接表，在顶点表结点中加一个入度域 `in`。这里沿用自己的邻接矩阵，另开 `inDeg`。队列里放的是**当前可以输出、尚未处理的顶点**，`order` 保存已经排好的顶点。若图有环，只输出判环结果。

```cpp
// 返回 true 时，order 保存完整的拓扑序，关键路径也用它
bool getTopoOrder(vector<int>& order) {
    order.clear();
    if (!directed) return false;

    vector<int> inDeg(numVer, 0);
    for (int i = 0; i < numVer; i++) {
        for (int j = 0; j < numVer; j++) {
            if (adjMatrix[i][j] != 0) inDeg[j]++;
        }
    }

    LinkQueue<int> q;
    for (int i = 0; i < numVer; i++) {
        if (inDeg[i] == 0) q.enQueue(i);
    }

    while (!q.isEmpty()) {
        int v = q.deQueue();
        order.push_back(v);
        for (int j = 0; j < numVer; j++) {
            if (adjMatrix[v][j] == 0) continue;
            inDeg[j]--;
            if (inDeg[j] == 0) q.enQueue(j);
        }
    }

    return (int)order.size() == numVer;
}

void printToPo() {
    if (!directed) {
        cout << "Directed graphs only" << endl;
        return;
    }
    vector<int> order;
    if (!getTopoOrder(order)) {
        cout << "loop" << endl;
        return;
    }
    cout << "ToPo order: ";
    for (int i = 0; i < numVer; i++) {
        cout << verList.getEleAtPos(order[i]) << " ";
    }
    cout << endl;
}
```

</details>

**复杂度**　课件用邻接表维护零入度顶点，每个顶点至多进出栈一次，每条弧至多删除一次，时间 **O(n + e)**。老师的矩阵版先用 O(n²) 统计入度，随后最多做 n 趟有变化的扫描和 1 趟空扫描。每个点只处理一次，内层删边循环合计最多扫 n 行，所以总时间仍为 **O(n²)**。练习版用矩阵和候选队列也为 O(n²)。三种实现的辅助空间均为 O(n)。

### 2、AOE 网和关键路径

#### AOE 网的定义与性质（第 153–156 页）

**AOE 网（边表示活动的网）**　在一个表示工程的**带权有向图**中，用**顶点表示事件**，用**有向边表示活动**，用**边上的权值表示活动的持续时间**，称这样的有向图为 AOE 网。可行的工程网络是有向无环图。

- 没有入边的顶点称为**始点（源点）**，表示整个工程开始。
- 没有出边的顶点称为**终点（汇点）**，表示整个工程结束。
- **事件**表示某个阶段的完成或开始这一时刻。只有**所有进入该顶点的活动都结束**，该事件才能发生。只有**该事件发生后**，从这个顶点出发的各活动才能开始。

<img width="500" height="275" alt="屏幕截图 2026-11-24 170951" src="https://github.com/user-attachments/assets/28e7ae6a-ce30-4481-a1cd-57b356a8f6ae" />

如第 154 页，事件 v₄ 要等活动 a₃ 和 a₄ **都结束**才发生。此后 a₆ 和 a₇ 可以同时开始。

<img width="505" height="247" alt="屏幕截图 2026-11-24 171137" src="https://github.com/user-attachments/assets/d135e7e9-d626-4949-8d59-7c8bcf57bf04" />

| 比较项 | AOV 网 | AOE 网 |
| --- | --- | --- |
| 顶点 | 活动 | 事件 |
| 有向边 | 活动之间的优先关系 | 活动 |
| 边上的权 | 表达先后关系时无需工期权值 | 活动的持续时间 |
| 要解决的问题 | 活动能按什么顺序进行，是否有循环依赖 | 工程至少需要多久，哪些活动影响工期 |

#### 关键路径、关键活动与最短工期

**关键路径**是在 AOE 网中**从始点到终点**具有**最大路径长度**的路径。这里的路径长度是该路径上**所有活动持续时间之和**。关键路径可能不止一条。

**关键活动**是位于关键路径上的活动。以最短工期为完工期限时，它的**时间余量为 0**，一旦延误就会推迟整个工程的完成时间。

**为什么最短工期反而等于最长路径长度？** 每条路径上的活动都必须依次完成，所以工期至少是每条路径的长度。没有相互制约的活动可以并行，若资源充足，每个活动一具备条件就开始，汇点会在最长的那条路径完成时发生。这就达到了工期的下界。

<img width="496" height="209" alt="屏幕截图 2026-11-24 173500" src="https://github.com/user-attachments/assets/1154bc6a-6764-451e-9c0e-d982aa62e966" />

#### 四个时间量和时间余量（第 157–162 页）

以下按课件中的单源点、单汇点工程计算。设始点为 s，终点为 t。顶点 vₖ 表示事件，活动 aᵢ 由弧 ⟨vₖ, vⱼ⟩ 表示，持续时间为 w(k, j)。**顶点用 ve、vl，边用 e、l。**

| 量 | 定义 | 计算方法 |
| --- | --- | --- |
| `ve[k]` | 事件 vₖ 的**最早发生时间**，即从始点到 vₖ 的最大路径长度 | 正拓扑序，`ve[s] = 0`。其余点对所有入弧 j → k 取 `max{ve[j] + w(j, k)}` |
| `vl[k]` | **在不推迟整个工期的前提下**，事件 vₖ 允许的**最迟发生时间** | 逆拓扑序，`vl[t] = ve[t]`。其余点对所有出弧 k → j 取 `min{vl[j] − w(k, j)}` |
| `e[i]` | 活动 aᵢ 的**最早开始时间**，即弧尾事件的最早发生时间 | `e[i] = ve[k]` |
| `l[i]` | 在不推迟工期的前提下，活动 aᵢ 的**最晚开始时间** | `l[i] = vl[j] − w(k, j)`，从弧头的最迟时刻倒扣工时 |
| `l[i] − e[i]` | 活动 aᵢ 的**时间余量**，即在不推迟工期的前提下，活动从最早开始时间起最多可推迟开工的时间 | **余量为 0 ⇔ 活动是关键活动** |

- **正推取最大**。多个前置活动都做完才能往下走，必须等最晚完成的那一个。终点的 `ve[t]` 就是最短工期。
- **逆推取最小**。每个后继都给当前事件一个最晚期限，要同时满足这些限制，就得选最早的那个期限。
- **按边算余量**。找出所有 `e[i] = l[i]` 的弧，沿弧的方向从始点连到终点，列出所有关键路径。

采用邻接表时，拓扑排序、正推、逆推和逐边判定关键活动合计用 **O(n + e)** 时间。若题目还要求列出所有关键路径，枚举时间还取决于路径的条数和长度。

<a name="code-aoe"></a>

<details markdown="1">
<summary>练习版 C++ · AOE 关键路径 · 工期、四个时间量、关键活动和全部关键路径</summary>

五份课堂源码中没有单独的关键路径函数，这里按课件的正推、逆推过程补写。先复制[拓扑排序](#code-topo)练习版里的 `getTopoOrder`，再加下面两个成员函数，调用 `g.printCriticalPath()`。本题假定只有一个始点和一个终点。先按拓扑序正推，再把同一序列倒过来逆推，最后用 DFS 枚举关键路径。

```cpp
// critical[u] 只存从 u 出发的关键活动的终点
void printRoutes(int u, int sink, const vector<vector<int>>& critical,
                 vector<int>& route) {
    route.push_back(u);
    if (u == sink) {
        for (int i = 0; i < (int)route.size(); i++) {
            if (i > 0) cout << " -> ";
            cout << verList.getEleAtPos(route[i]);
        }
        cout << endl;
    } else {
        for (int v : critical[u]) {
            printRoutes(v, sink, critical, route);
        }
    }
    route.pop_back();  // 回到分叉点，继续走下一条关键边
}

void printCriticalPath() {
    if (!directed || numVer == 0) {
        cout << "Invalid AOE network" << endl;
        return;
    }

    vector<int> order;
    if (!getTopoOrder(order)) {
        cout << "loop" << endl;
        return;
    }
    int source = order.front();
    int sink = order.back();

    // 1. 按拓扑序正推 ve，所有前置活动中最晚完成的决定开工时刻
    vector<long long> ve(numVer, 0);
    vector<bool> hasIn(numVer, false);
    vector<bool> hasOut(numVer, false);
    for (int u : order) {
        for (int v = 0; v < numVer; v++) {
            int w = adjMatrix[u][v];
            if (w == 0) continue;
            hasIn[v] = true;
            hasOut[u] = true;
            if (ve[u] + w > ve[v]) ve[v] = ve[u] + w;
        }
    }
    for (int i = 0; i < numVer; i++) {
        if ((!hasIn[i] && i != source) || (!hasOut[i] && i != sink)) {
            cout << "Need one source and one sink" << endl;
            return;
        }
    }

    // 2. 以工期为初值，按逆拓扑序求 vl
    long long duration = ve[sink];
    vector<long long> vl(numVer, duration);
    for (int i = numVer - 1; i >= 0; i--) {
        int u = order[i];
        for (int v = 0; v < numVer; v++) {
            int w = adjMatrix[u][v];
            if (w == 0) continue;
            if (vl[v] - w < vl[u]) vl[u] = vl[v] - w;
        }
    }

    cout << "duration = " << duration << endl;
    cout << "event  ve  vl" << endl;
    for (int i = 0; i < numVer; i++) {
        cout << verList.getEleAtPos(i) << "  " << ve[i] << "  " << vl[i] << endl;
    }

    // 3. 逐条弧计算 e、l 和余量，星号表示关键活动
    vector<vector<int>> critical(numVer);
    cout << "activity  e  l  slack" << endl;
    for (int u = 0; u < numVer; u++) {
        for (int v = 0; v < numVer; v++) {
            int w = adjMatrix[u][v];
            if (w == 0) continue;
            long long early = ve[u];
            long long late = vl[v] - w;
            cout << verList.getEleAtPos(u) << " -> " << verList.getEleAtPos(v)
                 << "  " << early << "  " << late << "  " << late - early;
            if (early == late) {
                critical[u].push_back(v);
                cout << "  *";
            }
            cout << endl;
        }
    }

    // 4. 只沿关键活动走，从始点到终点的每一条路径都要打印
    vector<int> route;
    cout << "Critical paths" << endl;
    printRoutes(source, sink, critical, route);
}
```

矩阵版在枚举路径之前用 **O(n²)** 时间。`critical` 存所有关键弧，辅助空间为 **O(n + e)**。DFS 每次回溯都弹出路径末尾的顶点，这样例 2 在 v₄ 分叉时，两条关键路径都能完整打印。

</details>

#### 例 1　最短工期为 10 天（第 155 页）

<img width="218" height="117" alt="屏幕截图 2026-11-24 172800" src="https://github.com/user-attachments/assets/745f8f25-018a-4911-bfb8-5b441eaa02c0" />

上支 v₀ → v₁ → v₃ 需要 5 + 3 = 8 天，下支 v₀ → v₂ → v₃ 需要 6 + 4 = 10 天。两支可以并行，结束事件必须等两支都完成，所以最短工期为 **max{8, 10} = 10 天**。

| 事件 | v₀ | v₁ | v₂ | v₃ |
| --- | --- | --- | --- | --- |
| ve | 0 | 5 | 6 | 10 |
| vl | 0 | 7 | 6 | 10 |

例如 `vl[1] = 10 − 3 = 7`，`vl[2] = 10 − 4 = 6`，于是 `vl[0] = min{7 − 5, 6 − 6} = 0`。

| 活动 | 弧 | 工时 | e | l | 余量 |
| --- | --- | --- | --- | --- | --- |
| a₀ | v₀ → v₁ | 5 | 0 | 2 | 2 |
| **a₁** | v₀ → v₂ | 6 | 0 | 0 | **0** |
| a₂ | v₁ → v₃ | 3 | 5 | 7 | 2 |
| **a₃** | v₂ → v₃ | 4 | 6 | 6 | **0** |

所以关键活动为 a₁、a₃，关键路径为 **v₀ → v₂ → v₃**。上支的两个活动共用 2 天余量，若 a₀ 已经推迟 2 天，a₂ 就要在第 7 天准时开始。

<details markdown="1">
<summary>展开这道题的原图和手算过程</summary>

<img width="218" height="117" alt="屏幕截图 2026-11-24 172800" src="https://github.com/user-attachments/assets/ecc4db8a-c8cd-4e72-8a67-f83c9b1ce0d8" />

<img width="1424" height="1050" alt="00931745d13e892cabcd0fa43c34d249" src="https://github.com/user-attachments/assets/c0b5efdb-dd34-404d-8abc-62036267b240" />

</details>

#### 例 2　两条关键路径（第 159–164 页）

先按拓扑序求 ve，再逆推 vl。v₄ 的两条入弧分别从 v₁、v₂ 来，两条出弧分别到 v₆、v₇。

- `ve[4] = max{6 + 1, 4 + 1} = 7`。
- `ve[8] = max{16 + 2, 14 + 4} = 18`，所以 `vl[8] = 18`。
- `vl[4] = min{16 − 9, 14 − 7} = 7`。

| 事件 | v₀ | v₁ | v₂ | v₃ | v₄ | v₅ | v₆ | v₇ | v₈ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ve | 0 | 6 | 4 | 5 | 7 | 7 | 16 | 14 | 18 |
| vl | 0 | 6 | 6 | 8 | 7 | 10 | 16 | 14 | 18 |

再按弧计算。以 a₈ 为例，`e[8] = ve[5] = 7`，`l[8] = vl[7] − 4 = 10`，余量为 3。

| 活动 | 弧 | 工时 | e | l | 余量 |
| --- | --- | --- | --- | --- | --- |
| **a₀** | v₀ → v₁ | 6 | 0 | 0 | **0** |
| a₁ | v₀ → v₂ | 4 | 0 | 2 | 2 |
| a₂ | v₀ → v₃ | 5 | 0 | 3 | 3 |
| **a₃** | v₁ → v₄ | 1 | 6 | 6 | **0** |
| a₄ | v₂ → v₄ | 1 | 4 | 6 | 2 |
| a₅ | v₃ → v₅ | 2 | 5 | 8 | 3 |
| **a₆** | v₄ → v₆ | 9 | 7 | 7 | **0** |
| **a₇** | v₄ → v₇ | 7 | 7 | 7 | **0** |
| a₈ | v₅ → v₇ | 4 | 7 | 10 | 3 |
| **a₉** | v₆ → v₈ | 2 | 16 | 16 | **0** |
| **a₁₀** | v₇ → v₈ | 4 | 14 | 14 | **0** |

**最短工期为 18 个时间单位。** 关键活动有 a₀、a₃、a₆、a₇、a₉、a₁₀。沿这些弧从始点走到终点，得到两条关键路径。

1. **v₀ → v₁ → v₄ → v₆ → v₈**，长度为 6 + 1 + 9 + 2 = 18。
2. **v₀ → v₁ → v₄ → v₇ → v₈**，长度为 6 + 1 + 7 + 4 = 18。

若只把 a₆ 缩短 1 个时间单位，第二条路径仍要 18，工期仍是 18。若把两条路径共有的 a₀ 缩短 1 个时间单位，两条都降到 17，其他路径都更短，工期就降到 17。要缩短工期，必须让**每一条原关键路径**都缩短，再重新计算最长路径。

<a name="code-practice"></a>

## 四、图算法强化题

这些补充函数都放在篇首练习版的图类里。题目和原来的思路见[算法题 1](./算法题1.md)和[算法题 2](./算法题2.md)。

<a name="code-euler"></a>

<details markdown="1">
<summary>练习版 C++ · 欧拉通路与回路判定 · eulerType()</summary>

对有边的无向简单图，先检查**所有非零度顶点连通**，再数奇度顶点。返回 0 表示无法一笔走完，1 表示有开放欧拉通路，2 表示有欧拉回路。输入为有向图或图中没有边时返回 −1，单独处理。

```cpp
int eulerType() {
    if (directed) return -1;
    vector<int> degree(numVer, 0);
    int start = -1;
    int odd = 0;
    for (int i = 0; i < numVer; i++) {
        for (int j = 0; j < numVer; j++) {
            if (adjMatrix[i][j] != 0) degree[i]++;
        }
        if (degree[i] > 0) start = i;
        if (degree[i] % 2 == 1) odd++;
    }
    if (start == -1) return -1;
    if (odd != 0 && odd != 2) return 0;

    // 从一个有边的顶点出发，孤立点不影响一笔画
    vector<bool> visited(numVer, false);
    LinkQueue<int> q;
    q.enQueue(start);
    visited[start] = true;
    while (!q.isEmpty()) {
        int u = q.deQueue();
        for (int v = 0; v < numVer; v++) {
            if (adjMatrix[u][v] == 0 || visited[v]) continue;
            visited[v] = true;
            q.enQueue(v);
        }
    }
    for (int i = 0; i < numVer; i++) {
        if (degree[i] > 0 && !visited[i]) return 0;
    }
    if (odd == 2) return 1;
    return 2;
}
```

两个分离的三角形中每个顶点的度都是 2，但从一个三角形走不到另一个，所以返回 0。矩阵版时间 O(n²)，辅助空间 O(n)。

</details>

<a name="code-bipartite"></a>

<details markdown="1">
<summary>练习版 C++ · 二分图判定 · BFS 两色染色</summary>

`color[i]` 取 −1 表示未分组，取 0、1 表示两组。每个尚未染色的连通分量都要重新启动 BFS。调用 `g.isBipartite(color)`，成功后可根据 `color` 输出两组顶点。

```cpp
bool isBipartite(vector<int>& color) {
    color.assign(numVer, -1);
    if (directed) return false;  // 本题输入为无向图
    LinkQueue<int> q;
    for (int start = 0; start < numVer; start++) {
        if (color[start] != -1) continue;
        color[start] = 0;
        q.enQueue(start);

        while (!q.isEmpty()) {
            int u = q.deQueue();
            for (int v = 0; v < numVer; v++) {
                if (adjMatrix[u][v] == 0) continue;
                if (color[v] == -1) {
                    color[v] = 1 - color[u];
                    q.enQueue(v);
                } else if (color[v] == color[u]) {
                    return false;
                }
            }
        }
    }
    return true;
}
```

若前一个分量是链，后一个分量是三角形，只从第 0 个顶点启动 BFS 会漏掉后面的冲突。矩阵版时间 O(n²)，辅助空间 O(n)。

</details>

<a name="code-cycles"></a>

<details markdown="1">
<summary>练习版 C++ · 有向图和无向图判环 · DFS</summary>

`state` 取 0、1、2，分别表示未访问、在当前递归栈中、已退出递归。无向图要排除沿原边回到父亲的情况。有向图只要遇到**仍在递归栈中的顶点**就找到了环。这里按简单图处理。

```cpp
bool cycleDFS(int u, int parent, vector<int>& state) {
    state[u] = 1;
    for (int v = 0; v < numVer; v++) {
        if (adjMatrix[u][v] == 0) continue;
        if (!directed && v == parent) continue;

        if (state[v] == 1) return true;
        if (state[v] == 0 && cycleDFS(v, u, state)) return true;
    }
    state[u] = 2;
    return false;
}

bool hasCycle() {
    vector<int> state(numVer, 0);
    for (int i = 0; i < numVer; i++) {
        if (state[i] == 0 && cycleDFS(i, -1, state)) return true;
    }
    return false;
}
```

例如 A → B、A → C、C → B。若先遍历完 B，再从 C 遇到 B，此时 `state[B] == 2`，仍然是无环图。矩阵版时间 O(n²)，辅助空间 O(n)。

</details>

<a name="code-scc"></a>

<details markdown="1">
<summary>练习版 C++ · 强连通分量 · Kosaraju 两次 DFS</summary>

第一次沿原图出边 DFS，在**递归返回前**把顶点压栈。第二次按弹栈顺序从未访问的顶点出发，沿反向边 DFS。邻接矩阵从按行查改成按列查，即可遍历转置图。

```cpp
void finishDFS(int u, vector<bool>& visited, vector<int>& order) {
    visited[u] = true;
    for (int v = 0; v < numVer; v++) {
        if (adjMatrix[u][v] != 0 && !visited[v]) {
            finishDFS(v, visited, order);
        }
    }
    order.push_back(u);  // 后序入栈
}

void reverseDFS(int u, vector<bool>& visited) {
    visited[u] = true;
    cout << verList.getEleAtPos(u) << " ";
    for (int v = 0; v < numVer; v++) {
        if (adjMatrix[v][u] != 0 && !visited[v]) {
            reverseDFS(v, visited);
        }
    }
}

void printStrongCC() {
    if (!directed) return;
    vector<bool> visited(numVer, false);
    vector<int> order;
    for (int i = 0; i < numVer; i++) {
        if (!visited[i]) finishDFS(i, visited, order);
    }

    visited.assign(numVer, false);
    while (!order.empty()) {
        int u = order.back();
        order.pop_back();
        if (visited[u]) continue;
        reverseDFS(u, visited);
        cout << endl;  // 每行是一个强连通分量
    }
}
```

两遍 DFS 都要覆盖整张图，中途清空访问标记。矩阵版时间 O(n²)，辅助空间 O(n)。若备有邻接表和逆邻接表，两遍共 O(n + e) 时间。

</details>

<a name="code-reverse"></a>

<details markdown="1">
<summary>练习版 C++ · 固定终点的最短路径 · 反向 Dijkstra</summary>

先复制 [Dijkstra](#code-dijkstra) 练习版的 `Dijkstra` 函数。传入 `true` 以后，松弛时读取的是 `adjMatrix[j][k]`。原图中 j 到终点的下一站是 k，因此从 j 顺着 `nextNode` 就能正向输出。`end` 传顶点名，例如 `g.distFromAllTo('E')`。

```cpp
void distFromAllTo(T end) {
    int target = verList.locateEle(end);
    if (target == -1) return;

    vector<long long> dist;
    vector<int> nextNode;
    Dijkstra(target, dist, nextNode, true);

    for (int i = 0; i < numVer; i++) {
        if (dist[i] == -1) {
            cout << verList.getEleAtPos(i) << " unreachable" << endl;
            continue;
        }
        for (int v = i; v != -1; v = nextNode[v]) {
            cout << verList.getEleAtPos(v);
            if (v != target) cout << " -> ";
        }
        cout << " , cost = " << dist[i] << endl;
    }
}
```

矩阵版只需运行一次 Dijkstra，时间 O(n²)，辅助空间 O(n)。

</details>

<a name="code-bridges"></a>

<details markdown="1">
<summary>练习版 C++ · 无向连通图的切割边（桥）· 生成树和跳边 DFS</summary>

沿用原题的思路。桥一定在每一棵生成树中，先调用 [Prim](#code-prim) 练习版的 `PrimMST` 缩小候选范围。再在**原图**中跳过候选边的两个方向，看两端能否绕路相通。

```cpp
bool reachWithoutEdge(int cur, int u, int v, vector<bool>& visited) {
    if (cur == v) return true;
    visited[cur] = true;
    for (int k = 0; k < numVer; k++) {
        if (adjMatrix[cur][k] == 0 || visited[k]) continue;
        if ((cur == u && k == v) || (cur == v && k == u)) continue;
        if (reachWithoutEdge(k, u, v, visited)) return true;
    }
    return false;
}

void printBridges() {
    AMGraph<T>* tree = PrimMST();
    if (tree == nullptr) {
        cout << "Need a connected undirected graph" << endl;
        return;
    }
    for (int u = 0; u < numVer; u++) {
        for (int v = u + 1; v < numVer; v++) {
            if (tree->adjMatrix[u][v] == 0) continue;
            vector<bool> visited(numVer, false);
            if (!reachWithoutEdge(u, u, v, visited)) {
                cout << verList.getEleAtPos(u) << " - "
                     << verList.getEleAtPos(v) << endl;
            }
        }
    }
    delete tree;
}
```

例如三角形 ABC 另接一条 CD，跳过 AB 还能经 C 绕到 B，跳过 CD 就到不了 D。只打印 CD。最多检查 n−1 条树边，矩阵版最坏时间 O(n³)，临时生成树占 O(n²) 空间。

</details>
