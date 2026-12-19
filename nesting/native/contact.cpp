// Kernel đặt mảnh quét hàng, gốc của Dang
// Bản này chỉ định dạng lại cho dễ đọc và bỏ các hàm solver không dùng (after, squeeze, obstacles);
// mọi phép tính giữ nguyên thứ tự, kết quả đã đối chiếu từng bit với bản gốc.
//
// Ý tưởng: tấm vải chia thành ROWS dải ngang, mỗi dải cao ROW_H.
//   - Một mảnh ở một góc xoay được "chiếu" lên các dải (Profile): với mỗi dải, khoảng x mà mảnh chiếm,
//     đã nới thêm khe GAP về bên phải và phía trên.
//   - Tấm vải (Field) lưu cho từng dải các khoảng x còn trống và mép phải xa nhất đã có mảnh (front).
//   - Đặt một mảnh = chọn dải đáy và x sao cho mọi dải mảnh phủ đều còn trống; điểm càng nhỏ càng tốt,
//     gồm phần vải bị bỏ phí phía sau mảnh và vị trí x. Có thể đặt sát front, hoặc chui vào hốc phía sau front.
// Chạy một luồng; hạn giờ so bằng CLOCK_MONOTONIC (cùng gốc với time.monotonic() của Python trên Linux).
#include <algorithm>
#include <cmath>
#include <ctime>
#include <map>
#include <utility>
#include <vector>

using namespace std;

namespace {

constexpr double SHEET_W = 6000;                    // chiều dài tấm (trục x), mm
constexpr double SHEET_H = 1500;                    // chiều rộng tấm (trục y), mm
constexpr double GAP = 1.025;                       // khe nới cho mỗi mảnh: hơn 1 mm để bù làm tròn theo dải
constexpr int ROWS = 600;                           // số dải ngang
constexpr double ROW_H = (SHEET_H + GAP) / ROWS;    // bề cao một dải (~2,5 mm)
constexpr int PLAN_COLS = 9;                        // số cột của một dòng kế hoạch (xem extend)

double now() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

struct Pt {
    double x, y;
};

// Một mảnh đã đặt: mã loại (lưu dạng double vì Python truyền mảng float64), tọa độ gốc, góc xoay.
struct Pose {
    double id, x, y, a;
};

// Hình chiếu của một mảnh ở một góc xoay lên các dải.
struct Profile {
    double ax, ay;          // độ lệch từ gốc mảnh tới góc dưới-trái khung bao (đã gồm bán kính)
    double width;           // bề rộng khung bao
    double theta;           // góc xoay
    vector<float> left;     // theo từng dải (tính từ đáy mảnh): mép trái, so với mép trái khung bao
    vector<float> right;    // theo từng dải: mép phải, đã cộng khe GAP
    int spine = 0;          // dải mảnh chiếm rộng nhất: dùng để dò hốc
    double ink = 0;         // tổng right của mọi dải: để tính phần bỏ phí phía sau mảnh

    // src: đỉnh của mảnh (gốc ở trung bình đỉnh); r: bán kính nếu là hình tròn (src khi đó là một điểm);
    // a: góc xoay; offset: dời đáy xuống chừng ấy mm khi đáy mảnh không trùng mép dải.
    Profile(const vector<Pt>& src, double r, double a, double offset = 0) : theta(a) {
        double top;
        vector<Pt> v = rotated_bounds(src, r, a, offset, top);
        int len = ceil((top - ay + GAP) / ROW_H - 1e-11);
        left.assign(len, 1e10);
        right.assign(len, -1e10);
        if (r) {
            mark_circle(r, len);
        } else {
            mark_polygon(v, len);
        }
        finish_rows(len);
    }

  private:
    // Xoay đỉnh, tính khung bao (ax, ay, width; mép trên ghi vào top); trả các đỉnh đã xoay.
    vector<Pt> rotated_bounds(const vector<Pt>& src, double r, double a, double offset, double& top) {
        vector<Pt> v;
        double c = cos(a), s = sin(a);
        top = -1e30;
        ax = ay = 1e30;
        width = -1e30;
        for (auto u : src) {
            Pt p{c * u.x - s * u.y, c * u.y + s * u.x};
            ax = min(ax, p.x - r);
            ay = min(ay, p.y - r);
            width = max(width, p.x + r);
            top = max(top, p.y + r);
            v.push_back(p);
        }
        width -= ax;
        ay -= offset;
        return v;
    }

    // Ghi khoảng [x, z] (tọa độ đã xoay) vào dải j, nới khe GAP về bên phải.
    void mark(int j, double x, double z) {
        left[j] = min(left[j], float(x - ax));
        right[j] = max(right[j], float(z - ax + GAP));
    }

    // Hình tròn tâm ở gốc: bề ngang tại khoảng cách d gần nhất từ tâm tới dải (đã nới GAP phía dưới).
    void mark_circle(double r, int len) {
        for (int j = 0; j < len; ++j) {
            double d = max({0., ay + j * ROW_H - GAP, -ay - (j + 1) * ROW_H});
            double w = sqrt(max(0., r * r - d * d));
            mark(j, -w, w);
        }
    }

    // Đa giác: mỗi cạnh được cắt theo mọi dải nó đi qua (dải nới GAP phía dưới), lấy cực trị x trong dải.
    void mark_polygon(const vector<Pt>& v, int len) {
        Pt p = v.back();
        for (auto t : v) {
            Pt l = p, h = t;
            p = t;
            if (l.y > h.y) swap(l, h);
            double k = h.y == l.y ? 0 : (h.x - l.x) / (h.y - l.y);
            for (int j = max(0, int((l.y - ay) / ROW_H)); j < len && ay + j * ROW_H <= h.y + GAP + 1e-9; j++) {
                double x = l.x + k * max(0., ay + j * ROW_H - GAP - l.y);
                double z = h.x - k * max(0., h.y - ay - (j + 1) * ROW_H);
                mark(j, min(x, z), max(x, z));
            }
        }
    }

    // Dải trống (mảnh không chạm) chép từ dải dưới; tính ink và spine.
    void finish_rows(int len) {
        for (int j = 0; j < len; ++j) {
            if (left[j] > right[j] && j > 0) {
                left[j] = left[j - 1];
                right[j] = right[j - 1];
            }
            ink += right[j];
            if (right[j] - left[j] > right[spine] - left[spine]) spine = j;
        }
    }
};

// Vị trí tốt nhất tìm được cho một mảnh.
struct Move {
    const Profile* p = nullptr;
    double score = 1e30;
    double x = 0;
    int row = 0;            // dải đáy
};

// Trọng số chấm điểm của một dòng kế hoạch (xem extend). Solver Python chỉ dùng scale và weight.
struct Weights {
    double scale;           // căn bậc hai diện tích mảnh: chuẩn hóa phần bỏ phí
    double weight;          // trọng số vị trí x
    double band;            // dải ưa thích (< 0: không có)
    double cost;            // phạt theo khoảng cách tới band
    double angle;           // góc ưa thích
    double align;           // phạt lệch góc
    int spacing;            // ưa dải là bội của spacing (0: không có)
};

// Trạng thái tấm vải.
struct Field {
    vector<pair<float, float>> free[ROWS];  // các khoảng x còn trống của từng dải, tăng dần
    float front[ROWS] = {};                 // mép phải xa nhất đã có mảnh, từng dải
    float hole[ROWS] = {};                  // khoảng trống lớn nhất nằm sau front, từng dải
    double sum[ROWS + 1] = {};              // tổng tích lũy của front (prepare): tính nhanh phần bỏ phí
    double limit;                           // mép phải được đặt

    explicit Field(double limit) : limit(limit) {
        for (auto& r : free) r.emplace_back(0, limit + GAP);
    }

    // Đặt mảnh p với đáy ở dải y, mép trái khung bao ở x: trừ khoảng mảnh chiếm khỏi các dải.
    void put(const Profile& p, int y, double x) {
        for (int k = 0; k < int(p.left.size()); k++) {
            int j = k + y;
            if (j < 0 || j >= ROWS) continue;
            float l = x + p.left[k], h = x + p.right[k];
            cut(free[j], l, h);
            front[j] = max(front[j], h);
            hole[j] = 0;
            for (auto [a, b] : free[j])
                if (b <= front[j] + .001f) hole[j] = max(hole[j], b - a);
        }
    }

    void prepare() {
        for (int i = 0; i < ROWS; i++) sum[i + 1] = sum[i] + front[i];
    }

    // Tìm chỗ tốt hơn best cho mảnh p: sát front, rồi (nếu pockets) trong các hốc phía sau front.
    void probe(const Profile& p, Move& best, const Weights& w, bool pockets) {
        int h = p.left.size(), last = ROWS - h;
        if (last < 0 || p.width > SHEET_W) return;
        probe_front(p, best, w, h, last);
        if (pockets) probe_pockets(p, best, w, h, last);
    }

  private:
    // Bỏ khoảng [l, h) khỏi danh sách khoảng trống r (tăng dần, không chồng nhau).
    static void cut(vector<pair<float, float>>& r, float l, float h) {
        auto it = lower_bound(r.begin(), r.end(), l, [](auto u, float v) { return u.second <= v; });
        while (it != r.end() && it->first < h) {
            auto [a, b] = *it;
            if (a < l) {
                it->second = l;
                ++it;
                if (b > h) {
                    r.insert(it, {h, b});
                    break;
                }
            } else if (h < b) {
                it->first = h;
                break;
            } else {
                it = r.erase(it);
            }
        }
    }

    // Với mỗi dải đáy i: dời mảnh sang phải tới khi chạm front ở mọi dải nó phủ, rồi chấm điểm.
    void probe_front(const Profile& p, Move& best, const Weights& w, int h, int last) {
        float dx[ROWS];
        fill(dx, dx + last + 1, 0.f);
        for (int j = 0; j < h; j++) {
            auto a = p.left[j];
            for (int i = 0; i <= last; i++) dx[i] = max(dx[i], front[i + j] - a);
        }
        double turn = w.align * (1 - cos(p.theta - w.angle)) * w.scale;
        for (int i = 0; i <= last; ++i) {
            double x = dx[i];
            if (x + p.width > limit + 1e-8) continue;
            // Phần vải giữa front cũ và mép trái mảnh, trên các dải mảnh phủ: bị bỏ phí.
            double spent = (h * x + p.ink - sum[i + h] + sum[i]) * ROW_H;
            double score = spent / w.scale + w.weight * (x + .45 * p.width) + turn + .45 * max(0., x + p.width - SHEET_W);
            if (w.band >= 0) score += w.cost * abs(i * ROW_H - w.band);
            if (w.spacing > 0) score += .5 * abs(remainder(double(i), double(w.spacing)));
            if (score < best.score) best = {&p, score, x, i};
        }
    }

    // Dò các hốc phía sau front: dải spine của mảnh phải lọt một khoảng trống đủ rộng,
    // rồi trượt x sang phải tới khi mọi dải còn lại cũng lọt (kiểm từ hai đầu vào giữa).
    void probe_pockets(const Profile& p, Move& best, const Weights& w, int h, int last) {
        int a = p.spine;
        float span = p.right[a] - p.left[a];
        for (int i = 0; i <= last; ++i) {
            if (hole[i + a] < span) continue;
            for (auto [lo, hi] : free[i + a]) {
                if (hi - lo < span || hi > front[i + a] + .001f) continue;
                double x = max(0., double(lo - p.left[a]));
                double xmax = min(limit - p.width, double(hi - p.right[a]));
                while (x <= xmax && w.weight * (x + .45 * p.width) < best.score) {
                    double jump = x, added = 0;
                    for (int j = 0; j < h; j++) {
                        int k = (j % 2 ? h - 1 - j / 2 : j / 2);
                        double l = x + p.left[k], r = x + p.right[k];
                        auto& v = free[i + k];
                        auto it = lower_bound(v.begin(), v.end(), r, [](auto u, double b) { return u.second < b; });
                        if (it == v.end()) {
                            jump = 1e20;
                            break;
                        }
                        if (it->first > l + 1e-6) {
                            jump = max(x + .001, it->first - double(p.left[k]));
                            break;
                        }
                        added += max(0., r - front[i + k]);
                    }
                    if (jump > x) {
                        x = jump;
                        continue;
                    }
                    double score = added * ROW_H / w.scale + w.weight * (x + .45 * p.width);
                    if (score < best.score) best = {&p, score, x, i};
                    break;
                }
            }
        }
    }
};

// Dữ liệu của một đề: hình các loại mảnh, bộ nhớ đệm hình chiếu theo (loại, góc), và trạng thái tấm đã lưu.
struct Library {
    vector<vector<Pt>> shapes;
    vector<double> radii;
    map<pair<int, double>, Profile> cache;
    map<int, Field> checkpoints;

    const Profile& get(int i, double a) {
        return cache.try_emplace(make_pair(i, a), shapes[i], radii[i], a).first->second;
    }
};

Weights weights_of(const double* z) {
    return {z[2], z[3], z[4], z[5], z[6], z[7], int(z[8])};
}

// Dựng lại tấm vải từ m mảnh đã đặt (khi không có trạng thái lưu sẵn).
void replay(Library& lib, Field& fld, const Pose* poses, int m) {
    for (int j = 0; j < m; j++) {
        auto v = poses[j];
        int i = v.id;
        Profile rot(lib.shapes[i], lib.radii[i], v.a);
        double s = max(0., (v.y + rot.ay) / ROW_H);
        int row = floor(s + 1e-9);
        double offset = (s - row) * ROW_H;
        if (abs(offset) > 1e-7) rot = Profile(lib.shapes[i], lib.radii[i], v.a, offset);
        fld.put(rot, row, v.x + rot.ax);
    }
}

// Nhìn trước hai mảnh: tạm đặt candidate, chấm chỗ của mảnh kế (other), cộng 45% điểm đó vào candidate.
void add_lookahead(Library& lib, Field& fld, Move& candidate, const double* other, int alt,
                   const double* angles, int pitch) {
    auto& pp = *candidate.p;
    float saved[ROWS];
    for (int u = 0; u < int(pp.right.size()); u++) {
        int r = candidate.row + u;
        saved[r] = fld.front[r];
        fld.front[r] = max(saved[r], float(candidate.x + pp.right[u]));
    }
    fld.prepare();
    Move next;
    for (int u = 0; u < int(other[1]); u++)
        fld.probe(lib.get(int(other[0]), angles[alt * pitch + u]), next, weights_of(other), false);
    candidate.score += next.p ? .45 * next.score : SHEET_W;
    for (int u = candidate.row; u < candidate.row + int(pp.right.size()); u++) fld.front[u] = saved[u];
    fld.prepare();
}

}  // namespace

extern "C" {

// n loại mảnh; counts[i] đỉnh của loại i nằm liền nhau trong pts; r[i] > 0 nếu loại i là hình tròn.
void* create(int n, const int* counts, const double* r, const Pt* pts) {
    auto lib = new Library;
    for (int i = 0; i < n; i++) {
        lib->shapes.emplace_back(pts, pts + counts[i]);
        pts += counts[i];
        lib->radii.push_back(r[i]);
    }
    return lib;
}

void release(void* obj) {
    delete static_cast<Library*>(obj);
}

// Đặt lần lượt n mảnh theo kế hoạch lên tấm đã có m mảnh (poses[0..m)); ghi các mảnh đặt được vào poses[m..).
//   plan: n dòng × PLAN_COLS cột: loại, số góc, scale, weight, band, cost, angle, align, spacing.
//   angles: n dòng × pitch cột, các góc được thử của từng mảnh.
//   lookahead: số mảnh kế tiếp được xét để chọn mảnh đặt trước (3 thì thêm nhìn trước hai mảnh).
//   failed[loại] = 1 khi loại đó hết chỗ (các bản sao sau bị bỏ qua).
//   prev: mã trạng thái đã lưu ứng với đúng m mảnh đó (bỏ qua việc dựng lại); save: mã để lưu trạng thái sau cùng.
// Trả số mảnh trên tấm (m + số đặt được). Hết giờ giữa chừng thì trả ngay, không lưu trạng thái.
int extend(void* obj, int m, Pose* poses, int n, const double* plan, const double* angles, int pitch,
           double deadline, int pockets, int lookahead, int* failed, double limit, int prev, int save) {
    Library& lib = *static_cast<Library*>(obj);
    auto prior = lib.checkpoints.find(prev);
    bool resumed = prior != lib.checkpoints.end();
    Field fld = resumed ? prior->second : Field(limit);
    if (!resumed) replay(lib, fld, poses, m);
    vector<int> seq(n);
    for (int j = 0; j < n; j++) seq[j] = j;
    int placed = m;
    for (int j = 0; j < n && now() < deadline; j++) {
        fld.prepare();
        Move best;
        int take = j;
        for (int q = j; q < min(n, j + lookahead); q++) {
            int ix = seq[q];
            auto z = plan + ix * PLAN_COLS;
            int i = z[0];
            if (failed[i] || (q > j && i == plan[seq[j] * PLAN_COLS])) continue;
            Move candidate;
            for (int u = 0; u < int(z[1]); u++) {
                if (now() >= deadline) return placed;
                fld.probe(lib.get(i, angles[ix * pitch + u]), candidate, weights_of(z), pockets);
            }
            if (!candidate.p) {
                failed[i] = 1;
                continue;
            }
            if (lookahead == 3 && j + 1 < n && q < j + 2 && (q != j || plan[seq[j + 1] * PLAN_COLS] != z[0])) {
                int alt = seq[q == j ? j + 1 : j];
                add_lookahead(lib, fld, candidate, plan + alt * PLAN_COLS, alt, angles, pitch);
            }
            candidate.score += .22 * (q - j) * z[2];
            if (candidate.score < best.score) {
                best = candidate;
                take = q;
            }
        }
        if (!best.p) continue;
        swap(seq[j], seq[take]);
        auto& p = *best.p;
        fld.put(p, best.row, best.x);
        poses[placed++] = {plan[seq[j] * PLAN_COLS], best.x - p.ax, best.row * ROW_H - p.ay, p.theta};
    }
    if (save >= 0) lib.checkpoints.insert_or_assign(save, std::move(fld));
    return placed;
}

}  // extern "C"
