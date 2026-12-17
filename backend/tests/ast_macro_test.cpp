#include <iostream>
#define PI 3.14159
#define SQUARE(x) ((x) * (x))

#ifndef DEBUG
#define DEBUG 1
#endif

#if DEBUG
#define MESSAGE "Debug mode"
#else
#define MESSAGE "Release mode"
#endif

int main() {
    double radius = 5;
    double area = PI * SQUARE(radius);

    std::cout << MESSAGE << " " << area << std::endl;
    return 0;
}
