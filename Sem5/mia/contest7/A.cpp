#include <bits/stdc++.h>
using namespace std;


int main()
{

    int n;
    cin >> n;
    vector<int> nums(n,0);
    for(int i=0;i<n;i++)
    {
        cin >> nums[i];
    }
    sort(nums.begin(),nums.end());
    if (n%2 == 0)
    {
        cout << n/2-1 << "\n";
        int j = n/2 - 1;
        for(int i=0;i<n/2-1;i++)
        {
            cout << nums[j] << " " << nums[i] << " ";
            j++;
        }
        cout << nums[j] << " " << nums[j+1];
    }
    else
    {
        cout << n/2 << "\n";
        int j = n/2;
        for(int i=0;i<n/2;i++)
        {
            cout << nums[j] << " " << nums[i] << " ";
            j++;
        }
        cout << nums[j];
    }
    
}