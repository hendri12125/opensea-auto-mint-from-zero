// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
contract HenCardDistributor {
    address public owner;
    constructor(){owner=msg.sender;}
    modifier onlyOwner(){require(msg.sender==owner,"not owner");_;}
    function fundAll(address[] calldata cards) external payable onlyOwner {
        require(cards.length>0,"no cards");
        uint256 amount=msg.value/cards.length;
        require(amount>0,"amount zero");
        for(uint256 i=0;i<cards.length;i++){
            (bool ok,)=payable(cards[i]).call{value:amount}("");
            require(ok,"transfer failed");
        }
    }
    function withdraw() external onlyOwner {
        (bool ok,)=payable(owner).call{value:address(this).balance}("");
        require(ok,"withdraw failed");
    }
    receive() external payable {}
}
