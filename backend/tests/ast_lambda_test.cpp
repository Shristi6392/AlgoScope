#include <iostream>
using namespace std;

int main() {
    int factor = 3;
    int sum = 0;

    auto multiply = [](int a, int b) {
        return a * b;
    };

    auto scale = [factor](int x) {
        return x * factor;
    };

    auto accumulate = [&sum](int x) {
        sum += x;
    };

    int result = scale(multiply(2, 4));
    accumulate(result);

    cout << result << " " << sum << endl;
    return 0;
}
