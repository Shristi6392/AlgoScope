#include <iostream>
using namespace std;

template <typename T>
T add(T a, T b) {
    return a + b;
}

template <class T>
class Box {
public:
    T value;

    Box(T v) {
        value = v;
    }
};

int main() {
    int result = add(10, 20);

    Box<int> box(50);

    cout << result << " " << box.value << endl;
    return 0;
}
