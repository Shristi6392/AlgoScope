#include <iostream>
using namespace std;

int add(int a, int b) {
    return a + b;
}

int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    int result = add(2, 3);
    int fact = factorial(5);
    cout << result << " " << fact;
    return 0;
}
