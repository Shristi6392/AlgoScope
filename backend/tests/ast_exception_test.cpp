#include <iostream>
#include <stdexcept>
using namespace std;

int main() {
    int value = 10;

    try {
        if (value > 5) {
            throw runtime_error("Value is too large");
        }
    }
    catch (const runtime_error& e) {
        cout << e.what() << endl;
    }
    catch (...) {
        cout << "Unknown exception" << endl;
    }

    return 0;
}
