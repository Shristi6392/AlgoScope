#include <iostream>
#include <vector>

typedef unsigned long ulong;
using Score = int;

int main() {
    int a = 10;
    int b(20);
    int c{30};
    int d = {40};

    Score marks{95};
    ulong total = 100;

    std::vector<int> values{1, 2, 3};

    std::cout << a + b + c + d + marks + total;
    return 0;
}
