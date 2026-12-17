#include <iostream>
using namespace std;

namespace Geometry {
    namespace Shapes {
        enum class Color {
            Red,
            Green,
            Blue
        };

        enum Direction {
            North = 1,
            South = 2
        };
    }
}

int main() {
    Geometry::Shapes::Color color = Geometry::Shapes::Color::Red;
    Geometry::Shapes::Direction direction = Geometry::Shapes::North;

    cout << static_cast<int>(color) << " " << direction << endl;
    return 0;
}
