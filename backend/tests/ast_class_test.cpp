#include <iostream>
using namespace std;

struct Student {
    int age;
    int marks;
};

class Calculator {
public:
    int value;

    int add(int a, int b) {
        return a + b;
    }
};

int main() {
    Student s;
    s.age = 20;
    s.marks = 95;

    Calculator calc;
    calc.value = calc.add(10, 20);

    cout << s.age << " " << calc.value << endl;

    return 0;
}
