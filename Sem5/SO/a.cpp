#include <iostream>
using namespace std;

bool f(int n)
{
    int i=1;
    while(n%++i%n > 0)
    {
    }
    return n==i;
}
int main()
{
    cout << f(100);
}