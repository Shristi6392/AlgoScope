#include <iostream>
using namespace std;

int main() {
    int choice = 2;

    switch (choice) {
        case 1:
            cout << "One";
            break;

        case 2:
            cout << "Two";
            break;

        default:
            cout << "Other";
    }

    return 0;
}
