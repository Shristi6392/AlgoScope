#include <iostream>
using namespace std;

class Vector2D {
public:
    int x, y;

    Vector2D(int a, int b) : x(a), y(b) {}

    Vector2D operator+(const Vector2D& other) {
        return Vector2D(x + other.x, y + other.y);
    }

    bool operator==(const Vector2D& other) {
        return x == other.x && y == other.y;
    }
};

int main() {
    Vector2D a(2, 3);
    Vector2D b(4, 5);

    Vector2D c = a + b;
    cout << (c == Vector2D(6, 8)) << endl;

    return 0;
}
