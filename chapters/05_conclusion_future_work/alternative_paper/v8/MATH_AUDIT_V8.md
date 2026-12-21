# Mathematical Audit V8 — G0-Core + G0-Exp (Phần 1–3)

Phần 1–2 kiểm toán G0-B (Proposition 2, exact DAG-MCF) và G0-C (aggregate switching budget, TU và tính nguyên). Phần 3 bổ sung Theorem 1 OpLoss-DRO cho sai số cộng trong G0-Exp.

## Phần 1 — G0-B: Proposition 2 — Exact DAG-MCF khi không có $B_{\mathrm{sw}}$

### Mệnh đề và giả thiết

Cho các kỳ $t=0,\ldots,T-1$, vùng $z\in[Z]$, cardinality cố định $K\in\{1,\ldots,Z\}$ (trường hợp $K=0$ tầm thường), trạng thái ban đầu $I\subseteq[Z]$ với $|I|=K$, và switching cap nguyên $c\ge0$. Gọi $x_{z,t}\in\{0,1\}$, $a_{z,t}=\max(x_{z,t}-x_{z,t-1},0)$ và $r_{z,t}=\max(x_{z,t-1}-x_{z,t},0)$ cho $t\ge1$. Giả sử:

1. **Thưởng khả phân:** tổng thưởng là $\sum_{t=0}^{T-1}\sum_z w_{z,t}x_{z,t}$.
2. **Chi phí đổi khả phân theo vùng kèm phí hub:** tại chuyển tiếp vào kỳ $t$, chi phí là $\sum_z(\gamma^+_{z,t}a_{z,t}+\gamma^-_{z,t}r_{z,t})+\gamma_t\sum_z a_{z,t}$ (hoặc hấp thụ $\gamma_t$ vào $\gamma^+_{z,t}$).
3. **Chi phí vòng tròn và hub không âm:** $\gamma^+_{z,t}+\gamma^-_{z,t}\ge0$ với mọi $z,t$, và $\gamma_t\ge0$ với mọi $t$.
4. Có switching cap theo kỳ $\sum_z a_{z,t}\le c$, nhưng **không** có tổng ngân sách ngày $B_{\mathrm{sw}}$ và **không** có risk-hinge/scenario constraints.

> **Proposition 2 (sufficient tractable subclass).** Với các giả thiết trên, bài toán tối đa hóa thưởng trừ chi phí đổi có quy dẫn chính xác sang minimum-cost flow trên DAG với $|V|=O(TZ)$, $|E|=O(TZ)$. Ma trận ràng buộc của mạng là totally unimodular (TU); với RHS nguyên, tồn tại nghiệm tối ưu nguyên trong exact arithmetic. Đây là một **lớp con đủ điều kiện tractable**, không phải phát biểu về mọi chi phí hay dạng ngân sách chuyển đổi.

### DAG time-expanded

Tạo source $S$, sink $Q$, hai nút $v^{in}_{z,t},v^{out}_{z,t}$ cho mỗi cặp vùng–kỳ và hai nút hub $H_t,H'_t$ cho mỗi chuyển tiếp $t=1,\ldots,T-1$.

- **Cung chọn vùng:** $v^{in}_{z,t}\to v^{out}_{z,t}$, capacity $[0,1]$, primary cost $-w_{z,t}$. Flow trên cung này chính là $x_{z,t}$.
- **Cung giữ vùng:** $v^{out}_{z,t-1}\to v^{in}_{z,t}$, capacity $[0,1]$, primary cost $0$.
- **Cung rời vùng:** $v^{out}_{z,t-1}\to H_t$, capacity $[0,1]$, primary cost $\gamma^-_{z,t}$.
- **Cung hub:** $H_t\to H'_t$, capacity $[0,c]$, primary cost $\gamma_t$.
- **Cung vào vùng:** $H'_t\to v^{in}_{z,t}$, capacity $[0,1]$, primary cost $\gamma^+_{z,t}$.
- **Khóa trạng thái ban đầu:** chỉ với $z\in I$, thêm $S\to v^{in}_{z,0}$ capacity $[0,1]$, cost $0$. Đặt supply của $S$ bằng đúng $K$, demand của $Q$ bằng $K$; nối $v^{out}_{z,T-1}\to Q$ capacity $[0,1]$, cost $0$. Không có cung nguồn vào vùng ngoài $I$ tại $t=0$.

Mỗi đơn vị flow đi qua đúng một cung chọn vùng mỗi kỳ. Capacity $1$ giới hạn mỗi vùng ở tối đa một đơn vị; flow bảo toàn và supply $K$ cho đúng $K$ vùng được chọn mỗi kỳ. Số đơn vị qua hub tại chuyển tiếp $t$ bằng số vùng được thêm, tức số swaps; capacity hub thực hiện đúng $c$. Các cung chỉ đi tiến theo thời gian, nên mạng là DAG. Mỗi lớp có $O(Z)$ nút/cung (kể cả hub có $O(Z)$ cung vào/ra), do đó $|V|,|E|=O(TZ)$.

### Tương đương hai chiều, độc lập với solver

**Chiều thuận (schedule $\Rightarrow$ flow).** Với lịch Top-$K$ khả thi, tại kỳ 0 gửi một đơn vị từ $S$ qua cung nguồn của mỗi $z\in I$ rồi qua cung chọn vùng. Ở chuyển tiếp $t$, vùng được giữ đi qua cung giữ; vùng bị loại đi từ $v^{out}_{z,t-1}$ qua $H_t\to H'_t$ rồi đến cung vào vùng được thêm. Vì cardinality luôn bằng $K$, additions bằng removals; tổng flow qua hub đúng bằng swaps và không quá $c$. Nối flow tới $Q$ ở kỳ cuối. Cung chọn vùng khôi phục đúng $x$, và tổng primary cost đúng âm thưởng cộng phí đổi. Flow này nguyên.

**Chiều ngược (flow $\Rightarrow$ schedule), trên luồng nguyên tối ưu từ điển.** Với luồng nguyên khả thi, mỗi cung chọn vùng có flow 0 hoặc 1; đặt $x_{z,t}$ bằng flow đó. Bảo toàn flow cho đúng $K$ cung chọn vùng hoạt động mỗi kỳ. Tuy nhiên, luồng khả thi có thể chứa *self-swap*: tại chuyển tiếp $t$, flow rời $z$ qua hub rồi quay vào chính $z$.

Xét self-swap trên vùng $z$ tại chuyển tiếp $t$, tức luồng nguyên thỏa $f(v^{out}_{z,t-1}\to H_t)=1$ và $f(H'_t\to v^{in}_{z,t})=1$. Tại $v^{out}_{z,t-1}$, bảo toàn luồng và capacity 1 của cung chọn vùng kỳ $t-1$ cho $f_{\mathrm{hold}}+f(v^{out}_{z,t-1}\to H_t)=x_{z,t-1}\le1$, buộc $f_{\mathrm{hold}}=0$. Vì mọi luồng vào $H_t$ đều đi qua duy nhất cung $H_t\to H'_t$, ta cũng có $f(H_t\to H'_t)\ge1$. Giảm 1 đơn vị trên ba cung $(v^{out}_{z,t-1}\to H_t)$, $(H_t\to H'_t)$, $(H'_t\to v^{in}_{z,t})$ và tăng 1 đơn vị trên cung giữ $v^{out}_{z,t-1}\to v^{in}_{z,t}$. Bảo toàn luồng và mọi capacity vẫn thỏa tại cả bốn nút (bất kể luồng tại hub có bị trộn với các vùng khác hay không).

Thay đổi primary cost là $-(\gamma^-_{z,t}+\gamma_t+\gamma^+_{z,t})\le0$ (đúng ngay cả khi $\gamma^+_{z,t}<0$ hoặc $\gamma^-_{z,t}<0$ riêng lẻ miễn $\gamma^+_{z,t}+\gamma^-_{z,t}\ge0$ và $\gamma_t\ge0$); thành phần phụ đếm lượt qua hub giảm đúng 1. Do đó tuple objective giảm nghiêm ngặt theo thứ tự từ điển, nên luồng tối ưu từ điển không còn self-swap. Không tồn tại chu trình nhiều bước qua hub vì mạng là DAG phân tầng chặt theo thời gian.

Với luồng tối ưu chính tắc đó, đọc $x_{z,t}$ từ các cung chọn vùng thu được lịch Top-$K$ khả thi có đúng objective chính (và đạt số swap nhỏ nhất trong tập các lịch tối ưu chính, khớp với Stage 2). Kết luận **không** khẳng định song ánh giữa toàn bộ luồng khả thi và toàn bộ lịch khả thi.

### TU, tuple-cost lexicographic và độ phức tạp

Ma trận nút–cung của mạng có hướng là ma trận incidence, do đó TU. Các capacity, supply và demand nguyên; bound biến tương đương các hàng đơn vị và vẫn giữ TU. Vì vậy LP relaxation có nghiệm tối ưu nguyên trong **exact arithmetic**. Phí $c$ chỉ là capacity cung hub, không đổi cấu trúc mạng.

Để loại self-swap mà vẫn ở trong cùng một mạng, gán mỗi cung tuple cost
$$c_e=(c_e^{\mathrm{primary}},\mathbf 1\{e\text{ là cung hub }H_t\to H'_t\})$$
và tối thiểu hóa theo thứ tự từ điển. Thành phần thứ hai chỉ tie-break sau primary objective. **Không** thêm ràng buộc primary cost $\le V^*$ hay $\ge V^*$ vào formulation. Tuple cost không tạo TU và không sửa ma trận; TU là thuộc tính của ma trận incidence gốc.

Trước khi khởi tạo SSP, cắt tỉa mọi đỉnh không với tới được từ $S$ trên DAG ban đầu (gồm $v^{in}_{z,0}, v^{out}_{z,0}$ với $z\notin I$, và khi $c=0$ là toàn bộ các đỉnh $z\notin I$ ở mọi kỳ); gọi đồ thị còn lại là $G=(V,E)$. Vì $G$ là DAG (không có chu trình), ngay cả khi primary costs âm (do $-w_{z,t}$, hoặc $\gamma^+_{z,t}<0$, $\gamma^-_{z,t}<0$), shortest-path distances $d_0(v)\in\mathbb R^2$ theo $(\mathbb R^2,+,\le_{\mathrm{lex}})$ tồn tại hữu hạn với mọi $v\in V$ và tính được trong $O(|V|+|E|)=O(TZ)$ theo thứ tự tô-pô. Đặt $\pi_0(v)=d_0(v)$, mọi cung thỏa $\bar c_{\pi_0}(u,v)=c(u,v)+\pi_0(u)-\pi_0(v)\succeq(0,0)$.

Ở lượt augment thứ $k\in\{1,\ldots,K\}$, chạy Dijkstra với binary heap trên đồ thị thặng dư $G_{f_{k-1}}$ dùng reduced pair cost $\bar c_{\pi_{k-1}}\succeq(0,0)$ để tìm khoảng cách $d_k(v)$ từ $S$ (nếu $Q$ không với tới thì bài toán vô nghiệm). Cập nhật potential theo phép **cộng dồn cắt cụt** (tránh $d_k(v)=+\infty$ và ngăn reduced cost âm ở các đỉnh tạm mất kết nối):
$$\pi_k(v)=\pi_{k-1}(v)+\min\big(d_k(v),\,d_k(Q)\big)\qquad\forall v\in V.$$
Kiểm tra: (i) với mọi $(u,v)\in E(G_{f_{k-1}})$ có $d_k(u)\prec d_k(Q)$, $\min(d_k(v),d_k(Q))\preceq d_k(v)\preceq d_k(u)+\bar c_{\pi_{k-1}}(u,v)\implies\bar c_{\pi_k}(u,v)\succeq(0,0)$; (ii) nếu $d_k(u)\succeq d_k(Q)$ hoặc $u$ không với tới thì $\pi_k(u)-\pi_{k-1}(u)=d_k(Q)\succeq\min(d_k(v),d_k(Q))\implies\bar c_{\pi_k}(u,v)\succeq\bar c_{\pi_{k-1}}(u,v)\succeq(0,0)$; (iii) trên mọi cung $(u,v)$ của đường ngắn nhất $S$–$Q$ đã chọn, $d_k(u)\preceq d_k(v)\preceq d_k(Q)$ và $d_k(v)=d_k(u)+\bar c_{\pi_{k-1}}(u,v)$, nên cung ngược $(v,u)$ mới sinh có $\bar c_{\pi_k}(v,u)=(0,0)\succeq(0,0)$. Do cung vào/ra $S,Q$ và các cung không thuộc hub có capacity $1$ cùng $c\in\mathbb Z_{\ge0}$, mỗi lượt đẩy đúng $1$ đơn vị luồng; với instance khả thi có đúng $K$ lượt Dijkstra, cho độ phức tạp phép toán $O(KTZ\log(TZ))$.

Đây là **độ phức tạp phép toán số học**, không phải bit complexity: encoding chi phí/rational, độ dài bit của potential và so sánh chính xác chưa được tính vào biểu thức trên. TU bảo đảm tính nguyên với dữ liệu nguyên trong exact arithmetic; khi đối chiếu implementation dùng solver số thực, sai số primal/dual/objective được kiểm riêng với tolerance $\le10^{-8}$. Tolerance đó là tiêu chuẩn kiểm chứng số, không phải giả thiết hay chứng minh của Proposition 2.

## Phần 2 — G0-C: Aggregate Budget $B_{\mathrm{sw}}$ và Risk-Hinge TU Audit

### Ba mệnh đề cần tách riêng

- **(M1) TU:** thuộc tính của toàn ma trận ràng buộc $A$ (mọi ma trận con vuông có determinant thuộc $\{-1,0,1\}$).
- **(M2) LP integrality của một thể hiện:** với RHS nguyên, mọi đỉnh tối ưu LP có nguyên hay không. TU đủ để bảo đảm tính nguyên với mọi RHS nguyên; một phản ví dụ phân số với RHS nguyên bác bỏ tính nguyên của thể hiện đó.
- **(M3) NP-hardness:** không suy ra từ việc $A$ không TU hoặc một LP relaxation có gap. Phản ví dụ dưới đây bác bỏ M1 cho formulation có $B_{\mathrm{sw}}$ và M2 cho instance đã nêu; nó **không** chứng minh NP-hardness.

### Phản ví dụ $B_{\mathrm{sw}}$: ma trận mở rộng, LP/IP và subdeterminant

Xét $K=1,T=3,Z=2,c=1,I=\{1\},B_{\mathrm{sw}}=1$. Tại $t=0$, vùng 1 được khóa. Đặt $q_1=x_{2,1}$ và $q_2=x_{2,2}$; do $K=1$, $x_{1,t}=1-q_t$. Đặt $u_t$ là additions/swaps tại chuyển tiếp vào $t$. Với hai vùng và một vị trí, tổng additions đúng bằng $|q_t-q_{t-1}|$; $q_0=0$. Vì $c=1$ và $q_t\in[0,1]$, cap từng giờ tự thỏa. Budget là $u_1+u_2\le1$.

Objective reward: tại $t=1$, chỉ vùng 2 có reward 1; tại $t=2$, chỉ vùng 1 có reward 1; kỳ đầu reward 0. Do đó $V=q_1+(1-q_2)=1+q_1-q_2$. Bỏ hằng số 1 khi tối ưu, vector objective trên biến $v=(q_1,q_2,u_1,u_2)$ là $c_{\mathrm{obj}}=(1,-1,0,0)$; cộng lại hằng số khi báo $V$.

Viết các hàng hinge của trị tuyệt đối $u_t\ge q_t-q_{t-1}$ và $u_t\ge q_{t-1}-q_t$, cùng budget và toàn bộ bound dưới dạng $A v\le b$. Theo thứ tự cột $[q_1,q_2,u_1,u_2]$, ma trận inequality đầy đủ của formulation rút gọn tương đương là
$$
A=\begin{bmatrix}
1&0&-1&0\\
-1&0&-1&0\\
-1&1&0&-1\\
1&-1&0&-1\\
0&0&1&1\\
1&0&0&0\\
0&1&0&0\\
-1&0&0&0\\
0&-1&0&0\\
0&0&-1&0\\
0&0&0&-1
\end{bmatrix},\quad
b=\begin{bmatrix}0\\0\\0\\0\\1\\1\\1\\0\\0\\0\\0\end{bmatrix},\quad
c_{\mathrm{obj}}=\begin{bmatrix}1\\-1\\0\\0\end{bmatrix}.
$$
Đây là formulation mở rộng rút gọn cho ngân sách tổng: $u_t$ tuyến tính hóa đúng tổng variation/additions. Mọi RHS đều nguyên.

Một nghiệm LP khả thi và tối ưu:
$$v^{LP}=(1/2,0,1/2,1/2),\qquad Av^{LP}=(0,-1,-1,0,1,1/2,0,-1/2,0,-1/2,-1/2)^\top\le b.$$
Lịch tương ứng có tại $t=1$ nửa đơn vị ở mỗi vùng, rồi tại $t=2$ chọn vùng 1 đầy đủ; tổng switching $1/2+1/2=1$. Objective đầy đủ $V^{LP}=1+q_1-q_2=3/2$.

Trong LP, nếu $q_1<q_2$ thì objective $q_1-q_2<0$; nếu $q_1\ge q_2$, budget đòi $q_1+(q_1-q_2)\le1$, kéo theo $q_1-q_2\le1/2$ (giá trị đạt tại $q_1=1/2,q_2=0$). Trong IP, $q_1,q_2\in\{0,1\}$. Các lựa chọn budget-feasible là $(0,0)$, $(0,1)$, $(1,1)$; $(1,0)$ cần hai swaps. Giá trị đầy đủ tương ứng là $1,0,1$, do đó $v^{IP}=(0,0,0,0)$ là một nghiệm tối ưu với $V^{IP}=1$. **Additive integrality gap** là $V^{LP}-V^{IP}=1/2$ (ratio $V^{LP}/V^{IP}=3/2$). Một script Python ngắn dùng SciPy LP và duyệt toàn bộ lịch nhị phân đã kiểm chứng các giá trị này.

Chứng chỉ tối ưu đối ngẫu chính xác cho bài toán LP rút gọn $\max c_{\mathrm{obj}}^\top v$ s.t. $Av\le b$ là
$$y^\star=(1/2,\,0,\,0,\,1/2,\,1/2,\,0,\,0,\,0,\,1/2,\,0,\,0)^\top\ge0,$$
thỏa $A^\top y^\star=(1,-1,0,0)^\top=c_{\mathrm{obj}}$ và $b^\top y^\star=1/2$, xác nhận $V^{\mathrm{LP}}=1+1/2=3/2$.

**Lưu ý quan trọng về chứng chỉ non-TU:** ma trận con $A'$ gồm 4 hàng đầu của $A$ có $\det(A')=-4$, nhưng **không chứa hàng ngân sách $B_{\mathrm{sw}}$ (hàng 5)** — riêng hai hàng đầu và hai cột $(q_1,u_1)$ là $\begin{bmatrix}1&-1\\-1&-1\end{bmatrix}$ đã có $\det=-2$ do phép tuyến tính hóa trị tuyệt đối $u_t\ge\pm(q_t-q_{t-1})$.

Để chứng minh trực tiếp rằng **việc thêm một hàng ngân sách $B_{\mathrm{sw}}$ vào ma trận liên thuộc TU của DAG-MCF phá vỡ tính TU**, xét chính instance $K=1,T=3,Z=2,c=1,I=\{1\},B_{\mathrm{sw}}=1$ trong formulation DAG-MCF mở rộng $[A_{\mathrm{inc}}; A_B]$ với hàng ngân sách $f(H_1\!\to\!H'_1)+f(H_2\!\to\!H'_2)\le1$. Trích ma trận con vuông $5\times5$ trên **5 hàng** $(H'_1,\,v^{in}_{2,1},\,v^{out}_{2,1},\,H_2,\,\mathrm{BUDGET})$ và **5 cột** $(h_1,\,a_{2,1},\,x_{2,1},\,r_{2,2},\,h_2)$ tương ứng với năm cung $(H_1\!\to\!H'_1,\,H'_1\!\to\!v^{in}_{2,1},\,v^{in}_{2,1}\!\to\!v^{out}_{2,1},\,v^{out}_{2,1}\!\to\!H_2,\,H_2\!\to\!H'_2)$:
$$B_5=\begin{bmatrix}
-1 & 1 & 0 & 0 & 0\\
0 & -1 & 1 & 0 & 0\\
0 & 0 & -1 & 1 & 0\\
0 & 0 & 0 & -1 & 1\\
1 & 0 & 0 & 0 & 1
\end{bmatrix},\qquad \det(B_5)=1\cdot\det(U_4)+1\cdot\det(L_4)=1+(-1)^4=2.$$
Vì $|\det(B_5)|=2>1$ và $B_5$ chứa trực tiếp hàng `BUDGET`, ma trận mở rộng của DAG-MCF + $B_{\mathrm{sw}}$ **không TU**. Trên chính instance này, DAG-MCF + $B_{\mathrm{sw}}=1$ cũng đạt $V^{\mathrm{LP}}=3/2$ (gửi $0.5$ đơn vị theo nhánh giữ $v^{out}_{1,0}\!\to\!v^{in}_{1,1}\!\to\!v^{out}_{1,1}\!\to\!v^{in}_{1,2}$ và $0.5$ đơn vị theo nhánh đổi qua $H_1\!\to\!H'_1\!\to\!v^{in}_{2,1}\!\to\!v^{out}_{2,1}\!\to\!H_2\!\to\!H'_2\!\to\!v^{in}_{1,2}$) so với $V^{\mathrm{IP}}=1$ (gap $=1/2$, ratio $=3/2$). Kết luận này chỉ bác bỏ M1 cho họ ma trận mở rộng và M2 cho instance nêu trên; **không** suy ra NP-hardness.

### Risk hinge: mở rộng ma trận riêng, không mượn chứng chỉ $B_{\mathrm{sw}}$

Một dạng hinge tuyến tính tổng quát, với scenario $s$ và transition $t$, là
$$u_{s,t}\ge -g_{s,t}^\top(x_t-x_{t-1}),\qquad u_{s,t}\ge0,$$
trong đó $g_{s,t}=e_t^{(s)}$ (Error-DRO) hoặc $g_{s,t}=\hat y_t+e_t^{(s)}$ (OpLoss-DRO).
Hàng mới có hệ số $+1$ ở cột $u_{s,t}$ và scenario-dependent coefficients trên trạng thái hai kỳ kề nhau. Hàng này ghép nhiều vùng và không chỉ là hàng incidence của mạng. Ma trận mở rộng cần được lập/kiểm riêng theo hinge và scenario; TU của ma trận flow ban đầu không tự động chứng minh TU sau khi thêm hàng. Audit này không đưa ra subdeterminant $|\det|>1$ độc lập cho hinge, nên không kết luận mọi risk-hinge formulation đều non-TU hay non-integral.

> “the existing network-flow integrality guarantee does not automatically extend to the risk-constrained formulation.”

### Bảng 4 trường hợp cấu trúc

| Ràng buộc | M1 — TU | M2 — LP integrality | Kết luận được phép |
|---|---|---|---|
| 1. Không $B_{\mathrm{sw}}$, không risk hinge | Có: network incidence matrix TU | Có với RHS/bounds nguyên | G0-B exact DAG-MCF và nghiệm tối ưu nguyên trong exact arithmetic. |
| 2. Có aggregate $B_{\mathrm{sw}}$, không risk hinge | Bác bỏ cho formulation: chứng chỉ $B_5$ chứa hàng `BUDGET` có $|\det B_5|=2$ (bản rút gọn có $|\det A'|=4$ nhưng không chứa hàng `BUDGET`) | Bác bỏ cho instance: $V^{LP}=1.5$, $V^{IP}=1$ | Có thể mất bảo đảm TU/tính nguyên; không kết luận NP-hard. |
| 3. Có risk hinge, không $B_{\mathrm{sw}}$ | Chưa chứng minh TU hay có phản ví dụ non-TU riêng | Chưa xác nhận tính nguyên của formulation hinge | Dùng câu bảo thủ ở trên; không mượn chứng chỉ budget. |
| 4. Có cả $B_{\mathrm{sw}}$ và risk hinge | Trong extended formulation DAG-MCF + $B_{\mathrm{sw}}$ + hinge, việc thêm cột $u_{s,t}$ và hàng hinge giữ nguyên khối $[A_{\mathrm{inc}}; A_B]$ nên $B_5$ vẫn là ma trận con ($|\det B_5|=2$); non-TU được chứng nhận **bởi $B_{\mathrm{sw}}$**, chưa quy cho hinge | Chưa đưa ra instance/gap riêng cho tổ hợp hinge + budget | Không quy kết thêm sự phá TU cho hinge; cần phân tích formulation kết hợp riêng trước khi phát biểu mạnh hơn. |

## Phần 3 — G0-Exp: Theorem 1 — OpLoss-DRO trên sai số cộng

### Ground metric mở rộng trên $\mathbb R^Z$ và Lipschitz modulus (không có $0\cdot\infty$)

Cố định một giờ $t$, viết $\hat y=\hat y_t$, $\Delta x=\Delta x_t$, $\hat\sigma=\hat\sigma_t$, $Z_0=\{z\in[Z]:\hat\sigma_z=0\}$ và $Z_+=[Z]\setminus Z_0$. Định nghĩa ground metric mở rộng $c_t:\mathbb R^Z\times\mathbb R^Z\to[0,+\infty]$ bởi
$$c_t(e,e')=\begin{cases}
\displaystyle\max_{z\in Z_+}\frac{|e_z-e'_z|}{\hat\sigma_z}, & \text{nếu } e_z=e'_z\;\forall z\in Z_0,\\[4pt]
+\infty, & \text{ngược lại,}
\end{cases}$$
với quy ước $\max(\varnothing)=0$ khi $Z_+=\varnothing$. Mọi coupling $\pi\in\Pi(Q,\hat P_{M,t})$ có chi phí hữu hạn $\mathbb E_\pi[c_t(e,e')]<\infty$ buộc thỏa $\pi(\{(e,e'):e_z=e'_z\;\forall z\in Z_0\})=1$; trên biến cố $\pi$-null $\{c_t=+\infty\}$ dùng quy ước Lebesgue chuẩn $0\cdot\infty=0$. (Riêng với ước lượng MAD $\hat\sigma_z=M^{-1}\sum_{s=1}^M|e_z^{(s)}|$, $\hat\sigma_z=0$ kéo theo $e_z^{(s)}=0$ với mọi $s$, song chứng minh dưới đây đúng với mọi tọa độ atom cố định trên $Z_0$.)

Đặt $\ell_t^{op}(e)=\max\{0,-(\hat y+e)^\top\Delta x\}$, $m_t=\mathbb E_{\hat P_{M,t}}[\ell_t^{op}(e)]$, $L_t=\sum_{z\in Z_+}\hat\sigma_z|\Delta x_z|$, và $g_s=-(\hat y+e_t^{(s)})^\top\Delta x$. Với mọi $(e,e')$ thỏa $e_z=e'_z\;\forall z\in Z_0$, do $u\mapsto\max(0,u)$ là 1-Lipschitz nên
$$|\ell_t^{op}(e)-\ell_t^{op}(e')|\le\Big|\sum_{z\in Z_+}(e_z-e'_z)\Delta x_z\Big|\le c_t(e,e')L_t.$$
Đây là cross-sectional, within-hour statement: $e_t$ là vector đồng thời trên các vùng; nó giữ phụ thuộc đồng thời giữa vùng trong cùng giờ. Mỗi giờ có ambiguity set riêng, vì thế không mô hình hóa phụ thuộc thời gian giữa các giờ.

### Theorem 1: cận trên, exact supremum và điều kiện cần–đủ cho attainment

Với $\rho\in[0,\infty)$, trên support $\mathbb R^Z$ không bị chặn,
$$\sup_{Q:W_{1,c_t}(Q,\hat P_{M,t})\le\rho}\mathbb E_Q[\ell_t^{op}(e)] = m_t+\rho L_t.\tag{T1}$$

**Cận trên bằng coupling.** Với mọi coupling $\pi\in\Pi(Q,\hat P_{M,t})$ có chi phí hữu hạn, $e_z=e'_z\;\forall z\in Z_0$ $\pi$-a.s., nên Lipschitz bound cho
$$\mathbb E_Q\ell_t^{op}\le m_t+L_t\mathbb E_\pi[c_t(e,e')].$$
Lấy infimum theo $\pi$ cho $\mathbb E_Q\ell_t^{op}\le m_t+L_tW_{1,c_t}(Q,\hat P_{M,t})\le m_t+\rho L_t$.

**Cận dưới / Exact supremum và điều kiện cần–đủ cho attainment.**

- **Trường hợp $\rho=0$ hoặc $L_t=0$:** mọi coupling thỏa $W_{1,c_t}(Q,\hat P_{M,t})\le\rho$ cho $\mathbb E_Q[\ell_t^{op}]=m_t$ (nếu $L_t=0$, $\ell_t^{op}(e)$ chỉ phụ thuộc $e_z$ với $z\in Z_0$ vốn bị khóa $\pi$-a.s., ngay cả khi $Z_+\ne\varnothing$). Do đó supremum bằng $m_t=m_t+\rho L_t$ và **đạt** bởi $Q^\star=\hat P_{M,t}$.
- **Trường hợp $\rho>0$ và $L_t>0$:** định nghĩa $v\in\mathbb R^Z$ với $v_z=-\hat\sigma_z\operatorname{sgn}(\Delta x_z)$ cho $z\in Z_+$ ($\operatorname{sgn}(0)=0$) và $v_z=0$ cho $z\in Z_0$. Khi đó $c_t(e_t^{(s)}+rv,e_t^{(s)})=r$ với mọi $r\ge0$ và $-v^\top\Delta x=L_t$. Với mọi $\epsilon\in\big(0,\,\min\{1,\rho L_t/\max_s(-g_s)_+\}\big]$ (bỏ vế sau nếu $\max_s(-g_s)_+=0$), đặt $R_\epsilon=\rho/\epsilon$ và
$$Q_\epsilon=(1-\epsilon)\hat P_{M,t}+\frac{\epsilon}{M}\sum_{s=1}^M\delta_{e_t^{(s)}+R_\epsilon v}.$$
Coupling giữ khối lượng $1-\epsilon$ tại chỗ và dịch phần $\epsilon$ theo $R_\epsilon v$ có chi phí đúng $\epsilon R_\epsilon=\rho$, nên $W_{1,c_t}(Q_\epsilon,\hat P_{M,t})\le\rho$. Hơn nữa $g_s+R_\epsilon L_t\ge0$ với mọi $s$, do đó
$$\mathbb E_{Q_\epsilon}[\ell_t^{op}]=(1-\epsilon)m_t+\epsilon\bar g_t+\rho L_t\xrightarrow{\epsilon\downarrow0}m_t+\rho L_t,$$
trong đó $\bar g_t=M^{-1}\sum_sg_s$. Kết hợp cận trên coupling cho **exact supremum equality** (T1).

**Điều kiện cần và đủ cho attainment khi $\rho>0, L_t>0$:** supremum **được đạt** bởi một phân phối $Q^\star\in\mathbb B_\rho(\hat P_{M,t})$ **khi và chỉ khi tồn tại ít nhất một atom $s^*\in\{1,\ldots,M\}$ với $g_{s^*}\ge0$**; ngược lại, **non-attainment xảy ra khi và chỉ khi $g_s<0$ với mọi $s\in\{1,\ldots,M\}$**.
- *Đủ:* nếu $\exists s^*:g_{s^*}\ge0$, chọn $Q^\star=\frac{1}{M}\delta_{e_t^{(s^*)}+M\rho v}+\frac{1}{M}\sum_{s\ne s^*}\delta_{e_t^{(s)}}$. Coupling chỉ dịch atom $s^*$ một khoảng $M\rho v$ có chi phí $\frac{1}{M}(M\rho)=\rho$, và $\ell_t^{op}(e_t^{(s^*)}+M\rho v)=g_{s^*}+M\rho L_t=\ell_t^{op}(e_t^{(s^*)})+M\rho L_t$, nên $\mathbb E_{Q^\star}[\ell_t^{op}]=m_t+\rho L_t$.
- *Cần:* giả sử $g_s<0$ với mọi $s$ (nên $m_t=0$) và tồn tại $Q^\star\in\mathbb B_\rho(\hat P_{M,t})$ đạt $m_t+\rho L_t=\rho L_t$. Vì $\hat P_{M,t}$ có support hữu hạn và $c_t\ge0$ là nửa liên tục dưới trên $\mathbb R^Z\times\mathbb R^Z$, tồn tại coupling tối ưu $\pi^\star\in\Pi(Q^\star,\hat P_{M,t})$ thỏa $\mathbb E_{\pi^\star}[c_t]\le\rho$. Bất đẳng thức coupling $\rho L_t=\mathbb E_{\pi^\star}[\ell_t^{op}(e)]\le L_t\mathbb E_{\pi^\star}[c_t]\le\rho L_t$ buộc $\mathbb E_{\pi^\star}[c_t]=\rho>0$ (nên biến cố $\{c_t>0\}$ có độ đo $\pi^\star$ dương) **và** $\ell_t^{op}(e)=L_t c_t(e,e')$ $\pi^\star$-a.s. Nhưng với mọi $s$ và mọi $e$ có $0<c_t(e,e_t^{(s)})<\infty$, ta có $\ell_t^{op}(e)\le\max(0,g_s+L_t c_t(e,e_t^{(s)}))<L_t c_t(e,e_t^{(s)})$ vì $g_s<0$ và $L_t c_t>0$ — mâu thuẫn trên tập $\{c_t>0\}$.

### Support vật lý và điều kiện cần đủ cho $\rho_{\min}$

Support outer-bound $\mathbb R^Z$ cho phép $\hat y+e$ âm. Để hạn chế phân phối vào $C_t=\{e:\hat y+e\ge0\}$, định nghĩa cho mỗi atom
$$d_s=\begin{cases}+\infty,&\exists z\in Z_0:e_z^{(s)}<-\hat y_z,\\[2pt]\max_{z\in Z_+}\dfrac{(-\hat y_z-e_z^{(s)})_+}{\hat\sigma_z},&\text{nếu không},\end{cases}\qquad \rho_{\min}=\frac1M\sum_{s=1}^M d_s,$$
với quy ước $\max(\varnothing)=0$ khi $Z_+=\varnothing$. Với bán kính hữu hạn $\rho\in[0,\infty)$ và empirical law trọng số đều $\hat P_{M,t}=M^{-1}\sum_{s=1}^M\delta_{e_t^{(s)}}$, tồn tại phân phối $Q\in\mathcal P(C_t)$ thỏa $W_{1,c_t}(Q,\hat P_{M,t})\le\rho$ **khi và chỉ khi** $\rho\ge\rho_{\min}$.

- **Cần:** với mọi $Q\in\mathcal P(C_t)$ và coupling $\pi\in\Pi(Q,\hat P_{M,t})$, phân rã $\pi=M^{-1}\sum_{s=1}^M\pi_s\otimes\delta_{e_t^{(s)}}$ (nếu có atom trùng nhau, chia đều phân phối có điều kiện cho các chỉ số trùng) với $\pi_s\in\mathcal P(C_t)$. Với mọi $e\in C_t$: nếu $\exists z\in Z_0:e_z^{(s)}<-\hat y_z$ thì $e_z\ge-\hat y_z>e_z^{(s)}$ kéo theo $c_t(e,e_t^{(s)})=+\infty=d_s$; ngược lại, với mọi $z\in Z_+$ ta có $|e_z-e_z^{(s)}|\ge(-\hat y_z-e_z^{(s)})_+$, nên $c_t(e,e_t^{(s)})\ge d_s$ (đúng cả khi $Z_+=\varnothing$ vì $c_t\ge0=d_s$). Lấy kỳ vọng rồi infimum theo $\pi$ cho $\rho_{\min}\le W_{1,c_t}(Q,\hat P_{M,t})\le\rho$ (đặc biệt nếu $\rho_{\min}=+\infty$ thì không có $\rho$ hữu hạn khả thi).
- **Đủ:** nếu $\rho\ge\rho_{\min}$ (nên mọi $d_s<\infty$, tức $e_z^{(s)}\ge-\hat y_z\;\forall z\in Z_0,s$), định nghĩa ánh xạ chiếu xác định $T(e)$ chỉ phụ thuộc $e$ bởi $T(e)_z=\max(e_z,-\hat y_z)$ với $z\in Z_+$ và $T(e)_z=e_z$ với $z\in Z_0$. Khi đó $T(e_t^{(s)})\in C_t$, $c_t(T(e_t^{(s)}),e_t^{(s)})=d_s$, và pushforward $Q=T_\#\hat P_{M,t}\in\mathcal P(C_t)$ có coupling $(\mathrm{id}\times T)_\#$ chi phí đúng $M^{-1}\sum_s d_s=\rho_{\min}\le\rho$.

*(Ghi chú: với ước lượng MAD $\hat\sigma_z=M^{-1}\sum_s|e_z^{(s)}|$ và dự báo không âm $\hat y_z\ge0$, mọi $z\in Z_0$ thỏa $e_z^{(s)}=0\ge-\hat y_z$, nên nhánh $d_s=+\infty$ không xảy ra trong mô hình thực nghiệm.)*

G2 phải đếm riêng số giờ–ngày có $\rho<\rho_{\min}$ và báo cạnh restricted–unrestricted gap; không đưa trường hợp infeasible vào trung bình gap.

### Rescaling về penalty diagonal và giới hạn $\beta\to1^-$

Với penalty hỗn hợp $\lambda[(1-\beta)m_t+\beta L_t]$, đặt $\tilde\lambda=\lambda(1-\beta)$ và $\rho=\beta/(1-\beta)$. Khi đó $\tilde\lambda(m_t+\rho L_t)=\lambda(1-\beta)m_t+\lambda\beta L_t$. Để biểu diễn giới hạn với hệ số diagonal cố định $\lambda_{\mathrm{diag}}>0$, chọn tham số hóa $\lambda(\beta)=\lambda_{\mathrm{diag}}/\beta$ với $\beta\in(0,1)$. Khi đó $\rho(\beta)=\beta/(1-\beta)\to+\infty$, $\tilde\lambda(\beta)=\lambda(\beta)(1-\beta)=\lambda_{\mathrm{diag}}/\rho(\beta)\to0^+$, và **giữ chính xác** $\tilde\lambda(\beta)\rho(\beta)=\lambda_{\mathrm{diag}}$, nên $\tilde\lambda(\beta)(m_t+\rho(\beta)L_t)\to\lambda_{\mathrm{diag}}L_t$. Không khẳng định điểm $\beta=1$ có bán kính hữu hạn.

### Controlled Scale Transformation và giới hạn code

Biến đổi kiểm tra $s\in\{0.05,0.2,1,5\}$ trên toàn bộ $(y,\hat y,e,\hat\sigma)\mapsto s(y,\hat y,e,\hat\sigma)$ giữ nguyên $y=\hat y+e$. Bất biến quyết định toàn policy chỉ theo sau cho objective/hạn chế thuần nhất bậc 1 và khi mọi hệ số tiền phạt cùng được đổi theo quy tắc tương ứng; phí cố định không được scale phá vỡ bất biến đó. Code V6 hiện có `Hysteresis` so mức chênh forecast với hằng số tuyệt đối $\tau$; đây không phải `σ-Hysteresis` và $\tau$ không co giãn theo đơn vị. Không tìm thấy triển khai `σ-Hysteresis` trong V5–V7. Vì vậy chưa thể xác nhận ứng viên sigma-adaptive tương lai không chứa phí/threshold cố định; protocol phải định nghĩa nó tường minh và kiểm tra homogeneous degree-1 trước khi gọi scale result là invariance.
