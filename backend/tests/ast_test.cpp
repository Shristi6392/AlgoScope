#include <iostream>
using namespace std;

int main() {
    int i = 0;

    if (i == 0) {
        i++;
    } else {
        i--;
    }

    while (i < 3) {
        i++;
    }

    do {
        i--;
    } while (i > 0);

    for (int j = 0; j < 2; j++) {
        for (int k = 0; k < 2; k++) {
            i++;
        }
    }

    return 0;
}
