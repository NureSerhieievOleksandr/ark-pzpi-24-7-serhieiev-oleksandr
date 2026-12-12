#include <iostream>
#include <cstring>
using namespace std;
#define MAX_USERS 100
class user_manager {
public:
    int* ids;
    int count;
    user_manager() {
        ids = new int[MAX_USERS];
        count = 0;
    }
    void AddUser(int id) {
        if (count < MAX_USERS) {
            ids[count++] = id;
        }
    }
    int GetUser(int index) {
        if (index < 0 || index >= count) return -1;
        return ids[index];
    }
};
