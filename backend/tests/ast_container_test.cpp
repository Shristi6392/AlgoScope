#include <iostream>
#include <vector>
#include <list>
#include <deque>
#include <stack>
#include <queue>
#include <map>
#include <unordered_map>
#include <set>
#include <unordered_set>

int main() {
    std::vector<int> numbers{1, 2, 3};
    std::list<int> linked{4, 5};
    std::deque<int> items{6, 7};

    std::stack<int> st;
    std::queue<int> q;
    std::priority_queue<int> pq;

    std::map<int, std::string> ordered;
    std::unordered_map<int, int> lookup;
    std::set<int> unique;
    std::unordered_set<int> fast_unique;

    numbers.push_back(4);
    st.push(10);
    q.push(20);
    pq.push(30);

    return 0;
}
