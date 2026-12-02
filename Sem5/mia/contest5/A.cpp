#include <bits/stdc++.h>
using namespace std;



int main()
{
    ios_base::sync_with_stdio(0);
    cin.tie(0);
    cout.tie(0);

    int n;
    cin >> n;
    vector<int> nums (n+1,0);
    int s=0;
    for(int i=1;i<=n;i++)
    {
        cin >> nums[i];
    }
    for(int i=1;i<=n;i++)
    {
        int depth=1;
        int manager = nums[i];
        while(manager != (-1))
        {
            depth++;
            manager=nums[manager];
        }
        if(depth > s)
        {
            s=depth;
        }

    }
    cout << s << endl;
}