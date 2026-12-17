#include <iostream>
using namespace std;

void update(int &value) {
    value = 50;
}

int main() {
    int x = 10;
    int &ref = x;

    ref = 25;
    update(x);

    cout << x << endl;

    return 0;
}
